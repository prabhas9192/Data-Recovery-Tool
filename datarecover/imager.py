"""
Disk imaging and cloning module.
Creates bit-by-bit raw forensic images with bad-sector handling,
real-time hashing (MD5 & SHA256), and progress telemetry.
"""

from __future__ import annotations
import os
import time
import hashlib
import threading
from typing import Dict, Any, Optional


class DiskImager:
    """Clones a disk, partition, or image file bit-by-bit into a target image."""

    def __init__(
        self,
        source_path: str,
        destination_path: str,
        chunk_size: int = 1024 * 1024,  # 1 MB
        sector_size: int = 512,
    ):
        self.source_path = source_path
        self.destination_path = destination_path
        self.chunk_size = chunk_size
        self.sector_size = sector_size

        self.state: str = "idle"  # idle, running, completed, stopped, error
        self.error_message: str = ""
        self.bytes_written: int = 0
        self.total_bytes: int = 0
        self.progress_pct: float = 0.0
        self.speed_bps: float = 0.0
        self.elapsed_seconds: float = 0.0
        self.eta_seconds: float = 0.0
        self.bad_sectors_count: int = 0

        self.sha256_hash: str = ""
        self.md5_hash: str = ""

        self._stop_requested = False
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None

        self._init_source_size()

    def _init_source_size(self) -> None:
        try:
            if os.path.isfile(self.source_path):
                self.total_bytes = os.path.getsize(self.source_path)
            elif os.path.exists(self.source_path):
                with open(self.source_path, "rb") as f:
                    f.seek(0, os.SEEK_END)
                    self.total_bytes = f.tell()
        except Exception:
            self.total_bytes = 0

    def start(self) -> None:
        """Start imaging task in background thread."""
        with self._lock:
            if self.state == "running":
                return
            self.state = "running"
            self._stop_requested = False
            self.bytes_written = 0
            self.bad_sectors_count = 0
            self.error_message = ""

        self._thread = threading.Thread(target=self._run_imaging, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Request immediate abort of imaging."""
        with self._lock:
            self._stop_requested = True
            if self.state == "running":
                self.state = "stopped"

    def _run_imaging(self) -> None:
        start_time = time.time()
        last_speed_time = start_time
        bytes_at_last_check = 0

        sha256 = hashlib.sha256()
        md5 = hashlib.md5()

        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.destination_path)), exist_ok=True)

            with open(self.source_path, "rb") as src, open(self.destination_path, "wb") as dst:
                if self.total_bytes == 0:
                    src.seek(0, os.SEEK_END)
                    self.total_bytes = src.tell()
                    src.seek(0)

                current_pos = 0

                while not self._stop_requested:
                    try:
                        chunk = src.read(self.chunk_size)
                        if not chunk:
                            break

                        dst.write(chunk)
                        sha256.update(chunk)
                        md5.update(chunk)
                        chunk_len = len(chunk)
                        current_pos += chunk_len

                    except (OSError, IOError):
                        # Bad sector encounter: fall back to sector-by-sector read
                        src.seek(current_pos)
                        try:
                            sec_chunk = src.read(self.sector_size)
                            if not sec_chunk:
                                break
                            dst.write(sec_chunk)
                            sha256.update(sec_chunk)
                            md5.update(sec_chunk)
                            current_pos += len(sec_chunk)
                        except (OSError, IOError):
                            # Unreadable sector: write zero filler to keep image aligned
                            zero_fill = b"\x00" * self.sector_size
                            dst.write(zero_fill)
                            sha256.update(zero_fill)
                            md5.update(zero_fill)
                            current_pos += self.sector_size
                            src.seek(current_pos)
                            with self._lock:
                                self.bad_sectors_count += 1

                    # Telemetry update
                    now = time.time()
                    time_diff = now - last_speed_time
                    if time_diff >= 0.5:
                        with self._lock:
                            self.bytes_written = current_pos
                            if self.total_bytes > 0:
                                self.progress_pct = min(100.0, round((self.bytes_written / self.total_bytes) * 100.0, 2))
                            diff_bytes = self.bytes_written - bytes_at_last_check
                            self.speed_bps = diff_bytes / time_diff
                            last_speed_time = now
                            bytes_at_last_check = self.bytes_written
                            self.elapsed_seconds = now - start_time
                            remaining = max(0, self.total_bytes - self.bytes_written)
                            self.eta_seconds = (remaining / self.speed_bps) if self.speed_bps > 0 else 0.0

            with self._lock:
                if not self._stop_requested:
                    self.state = "completed"
                    self.bytes_written = current_pos
                    self.progress_pct = 100.0
                    self.elapsed_seconds = time.time() - start_time
                    self.eta_seconds = 0.0
                    self.sha256_hash = sha256.hexdigest()
                    self.md5_hash = md5.hexdigest()

        except Exception as e:
            with self._lock:
                self.state = "error"
                self.error_message = str(e)

    def get_status(self) -> Dict[str, Any]:
        """Return snapshot of imaging status."""
        with self._lock:
            return {
                "state": self.state,
                "error_message": self.error_message,
                "source_path": self.source_path,
                "destination_path": self.destination_path,
                "bytes_written": self.bytes_written,
                "total_bytes": self.total_bytes,
                "progress_pct": self.progress_pct,
                "speed_bps": round(self.speed_bps, 2),
                "elapsed_seconds": round(self.elapsed_seconds, 1),
                "eta_seconds": round(self.eta_seconds, 1),
                "bad_sectors_count": self.bad_sectors_count,
                "sha256": self.sha256_hash,
                "md5": self.md5_hash,
            }
