"""
File carving engine for raw disks, partitions, and disk images.
Scans byte streams for file signatures, calculates boundaries,
and extracts intact recovered files.
"""

from __future__ import annotations
import os
import time
import math
import hashlib
import threading
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any, Callable

from .signatures import (
    FileSignature,
    SIGNATURES,
    get_signatures_by_category,
    detect_office_variant,
)


@dataclass
class CarvedFile:
    """Represents a file identified and carved from storage media."""
    id: str
    name: str
    signature_name: str
    category: str
    extension: str
    mime_type: str
    start_offset: int
    end_offset: int
    size: int
    confidence: float
    status: str = "Carved"  # "Carved" | "Recovered" | "Partial"
    sha256: str = ""
    md5: str = ""
    source_path: str = ""
    extracted_path: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class CarverScanner:
    """
    Streaming file carver that reads storage devices or image files
    in overlapping chunks, searching for known headers and structures.
    """

    def __init__(
        self,
        source_path: str,
        signatures: Optional[List[FileSignature]] = None,
        chunk_size: int = 1024 * 1024,  # 1 MB chunk
        overlap_size: int = 64 * 1024,   # 64 KB overlap
        sector_alignment: int = 512,     # 512 for sector-aligned, 1 for deep unaligned
        mode: str = "deep",              # "quick" (512-aligned) or "deep" (all/byte-aligned)
    ):
        self.source_path = source_path
        self.signatures = signatures or list(SIGNATURES)
        self.chunk_size = max(64 * 1024, chunk_size)
        self.overlap_size = overlap_size
        self.sector_alignment = sector_alignment if mode == "quick" else 1
        self.mode = mode

        # Scanning State
        self.state: str = "idle"  # idle, running, paused, completed, stopped, error
        self.error_message: str = ""
        self.bytes_scanned: int = 0
        self.total_bytes: int = 0
        self.progress_pct: float = 0.0
        self.scan_speed_bps: float = 0.0
        self.start_time: float = 0.0
        self.elapsed_seconds: float = 0.0
        self.eta_seconds: float = 0.0

        # Found Files & Statistics
        self.found_files: List[CarvedFile] = []
        self.category_counts: Dict[str, int] = {}
        self._lock = threading.Lock()
        self._pause_event = threading.Event()
        self._pause_event.set()
        self._stop_requested = False
        self._worker_thread: Optional[threading.Thread] = None

        self._init_source_size()

    def _init_source_size(self) -> None:
        """Determine total bytes of the source file or block device."""
        try:
            if os.path.isfile(self.source_path):
                self.total_bytes = os.path.getsize(self.source_path)
            elif os.path.exists(self.source_path):
                # Try block device size via seek
                with open(self.source_path, "rb") as f:
                    f.seek(0, os.SEEK_END)
                    self.total_bytes = f.tell()
            else:
                self.total_bytes = 0
        except Exception:
            self.total_bytes = 0

    def start(self) -> None:
        """Start the carving process in a background thread."""
        with self._lock:
            if self.state == "running":
                return
            self.state = "running"
            self.bytes_scanned = 0
            self.found_files.clear()
            self.category_counts.clear()
            self.start_time = time.time()
            self._stop_requested = False
            self._pause_event.set()

        self._worker_thread = threading.Thread(target=self._run_scan, daemon=True)
        self._worker_thread.start()

    def pause(self) -> None:
        """Pause the active carving process."""
        with self._lock:
            if self.state == "running":
                self.state = "paused"
                self._pause_event.clear()

    def resume(self) -> None:
        """Resume a paused carving process."""
        with self._lock:
            if self.state == "paused":
                self.state = "running"
                self._pause_event.set()

    def stop(self) -> None:
        """Cancel and stop the carving scan."""
        with self._lock:
            self._stop_requested = True
            self._pause_event.set()
            if self.state in ("running", "paused"):
                self.state = "stopped"

    def _run_scan(self) -> None:
        """Main carving loop executing in background thread."""
        try:
            if not os.path.exists(self.source_path):
                with self._lock:
                    self.state = "error"
                    self.error_message = f"Source not found: {self.source_path}"
                return

            with open(self.source_path, "rb") as f:
                if self.total_bytes == 0:
                    f.seek(0, os.SEEK_END)
                    self.total_bytes = f.tell()
                    f.seek(0)

                current_offset = 0
                file_counter = 1
                last_speed_check = time.time()
                bytes_at_last_check = 0

                while not self._stop_requested:
                    self._pause_event.wait()
                    if self._stop_requested:
                        break

                    f.seek(current_offset)
                    # Read chunk + overlap to catch signatures crossing chunk boundaries
                    read_len = self.chunk_size + self.overlap_size
                    chunk = f.read(read_len)
                    if not chunk:
                        break

                    actual_read = len(chunk)
                    scan_limit = min(self.chunk_size, actual_read)

                    # Iterate over current window to detect signatures
                    step = self.sector_alignment
                    pos = 0

                    while pos < scan_limit:
                        for sig in self.signatures:
                            sig_len = len(sig.header)
                            check_offset = pos + sig.header_offset
                            if check_offset + sig_len > actual_read:
                                continue

                            if chunk[check_offset:check_offset + sig_len] == sig.header:
                                # Header matched! Determine file length
                                match_abs_offset = current_offset + pos
                                estimated_size: Optional[int] = None

                                # Strategy 1: Dedicated dynamic size calculator
                                if sig.size_calculator:
                                    # Provide buffer with enough context
                                    calc_data = chunk[pos:]
                                    if len(calc_data) < 2 * 1024 * 1024 and actual_read == read_len:
                                        # Need more data to accurately calculate
                                        peek_curr = f.tell()
                                        f.seek(match_abs_offset)
                                        peek_buf = f.read(min(32 * 1024 * 1024, sig.max_size))
                                        f.seek(peek_curr)
                                        estimated_size = sig.size_calculator(peek_buf, 0)
                                    else:
                                        estimated_size = sig.size_calculator(calc_data, 0)

                                # Strategy 2: Footer search if no size calculator or if calculator returned None
                                if not estimated_size and sig.footer:
                                    peek_curr = f.tell()
                                    f.seek(match_abs_offset)
                                    footer_scan_buf = f.read(min(sig.max_size, 32 * 1024 * 1024))
                                    f.seek(peek_curr)
                                    footer_idx = footer_scan_buf.rfind(sig.footer)
                                    if footer_idx != -1 and footer_idx >= sig.min_size:
                                        estimated_size = footer_idx + len(sig.footer)

                                # Strategy 3: Default fallback size if footer not found
                                if not estimated_size:
                                    estimated_size = min(sig.max_size, 1024 * 1024)  # 1MB placeholder slice

                                # Cap within safe bounds
                                estimated_size = max(sig.min_size, min(estimated_size, sig.max_size))

                                # Read header snippet for validation
                                peek_curr = f.tell()
                                f.seek(match_abs_offset)
                                val_buf = f.read(min(estimated_size, 64 * 1024))
                                f.seek(peek_curr)

                                confidence = 0.8
                                if sig.validator:
                                    confidence = sig.validator(val_buf)

                                if confidence <= 0.0:
                                    continue

                                # Refine extension for Office zip archives
                                extension = sig.extension
                                if extension == "zip":
                                    extension = detect_office_variant(val_buf)

                                carved_id = f"file_{file_counter:05d}"
                                carved_name = f"carved_{match_abs_offset:010d}.{extension}"

                                carved_file = CarvedFile(
                                    id=carved_id,
                                    name=carved_name,
                                    signature_name=sig.name,
                                    category=sig.category,
                                    extension=extension,
                                    mime_type=sig.mime_type,
                                    start_offset=match_abs_offset,
                                    end_offset=match_abs_offset + estimated_size,
                                    size=estimated_size,
                                    confidence=round(confidence, 2),
                                    status="Carved",
                                    source_path=self.source_path,
                                )

                                with self._lock:
                                    self.found_files.append(carved_file)
                                    self.category_counts[sig.category] = (
                                        self.category_counts.get(sig.category, 0) + 1
                                    )
                                    file_counter += 1

                                # Skip ahead past the found file's minimum size or 512 bytes
                                skip_bytes = max(step, min(estimated_size, 512))
                                pos += skip_bytes - step
                                break

                        pos += step

                    current_offset += scan_limit
                    with self._lock:
                        self.bytes_scanned = current_offset
                        if self.total_bytes > 0:
                            self.progress_pct = min(100.0, round((self.bytes_scanned / self.total_bytes) * 100.0, 2))
                        else:
                            self.progress_pct = 0.0

                        # Speed calculation every 0.5s
                        now = time.time()
                        time_diff = now - last_speed_check
                        if time_diff >= 0.5:
                            bytes_diff = self.bytes_scanned - bytes_at_last_check
                            self.scan_speed_bps = bytes_diff / time_diff
                            last_speed_check = now
                            bytes_at_last_check = self.bytes_scanned

                            self.elapsed_seconds = now - self.start_time
                            remaining_bytes = max(0, self.total_bytes - self.bytes_scanned)
                            if self.scan_speed_bps > 0:
                                self.eta_seconds = remaining_bytes / self.scan_speed_bps
                            else:
                                self.eta_seconds = 0.0

                    if actual_read < read_len:
                        break

            with self._lock:
                if not self._stop_requested:
                    self.state = "completed"
                    self.progress_pct = 100.0
                    self.bytes_scanned = self.total_bytes
                    self.elapsed_seconds = time.time() - self.start_time
                    self.eta_seconds = 0.0
        except Exception as e:
            with self._lock:
                self.state = "error"
                self.error_message = str(e)

    def get_status(self) -> Dict[str, Any]:
        """Return a snapshot of scanner progress and metrics."""
        with self._lock:
            return {
                "state": self.state,
                "error_message": self.error_message,
                "bytes_scanned": self.bytes_scanned,
                "total_bytes": self.total_bytes,
                "progress_pct": self.progress_pct,
                "scan_speed_bps": round(self.scan_speed_bps, 2),
                "elapsed_seconds": round(self.elapsed_seconds, 1),
                "eta_seconds": round(self.eta_seconds, 1),
                "found_count": len(self.found_files),
                "category_counts": dict(self.category_counts),
                "source_path": self.source_path,
                "mode": self.mode,
            }

    def get_results(
        self,
        category: Optional[str] = None,
        search: Optional[str] = None,
        offset: int = 0,
        limit: int = 50,
    ) -> Dict[str, Any]:
        """Query carved files with filtering and pagination."""
        with self._lock:
            items = list(self.found_files)

        if category and category.lower() != "all":
            items = [f for f in items if f.category.lower() == category.lower()]

        if search:
            query = search.lower()
            items = [
                f for f in items
                if query in f.name.lower() or query in f.extension.lower() or query in f.signature_name.lower()
            ]

        total_filtered = len(items)
        paginated = items[offset:offset + limit]

        return {
            "total": total_filtered,
            "offset": offset,
            "limit": limit,
            "files": [f.to_dict() for f in paginated],
        }

    def extract_file(self, file_id: str, destination_dir: str) -> Optional[CarvedFile]:
        """Extract a single carved file to the destination directory."""
        target: Optional[CarvedFile] = None
        with self._lock:
            for f in self.found_files:
                if f.id == file_id:
                    target = f
                    break

        if not target:
            return None

        os.makedirs(destination_dir, exist_ok=True)
        dest_path = os.path.join(destination_dir, target.name)

        # Avoid overwriting existing files with same name
        base, ext = os.path.splitext(target.name)
        counter = 1
        while os.path.exists(dest_path):
            dest_path = os.path.join(destination_dir, f"{base}_{counter}{ext}")
            counter += 1

        sha256_hash = hashlib.sha256()
        md5_hash = hashlib.md5()

        with open(target.source_path, "rb") as src, open(dest_path, "wb") as dst:
            src.seek(target.start_offset)
            remaining = target.size
            chunk_size = 64 * 1024

            while remaining > 0:
                to_read = min(remaining, chunk_size)
                data = src.read(to_read)
                if not data:
                    break
                dst.write(data)
                sha256_hash.update(data)
                md5_hash.update(data)
                remaining -= len(data)

        target.sha256 = sha256_hash.hexdigest()
        target.md5 = md5_hash.hexdigest()
        target.status = "Recovered"
        target.extracted_path = dest_path

        return target

    def extract_all(self, destination_dir: str, category: Optional[str] = None) -> List[CarvedFile]:
        """Extract all (or filtered) carved files to destination directory."""
        with self._lock:
            targets = list(self.found_files)

        if category and category.lower() != "all":
            targets = [t for t in targets if t.category.lower() == category.lower()]

        recovered: List[CarvedFile] = []
        for f in targets:
            rec = self.extract_file(f.id, destination_dir)
            if rec:
                recovered.append(rec)
        return recovered

    def read_file_preview(self, file_id: str, max_bytes: int = 1024 * 1024) -> Optional[bytes]:
        """Read file raw bytes for inspection/preview."""
        target: Optional[CarvedFile] = None
        with self._lock:
            for f in self.found_files:
                if f.id == file_id:
                    target = f
                    break

        if not target:
            return None

        with open(target.source_path, "rb") as src:
            src.seek(target.start_offset)
            return src.read(min(target.size, max_bytes))
