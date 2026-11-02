"""
File signature database and structure parsers for data carving.
Provides magic byte definitions, length calculation heuristics,
and integrity validation functions.
"""

from __future__ import annotations
import struct
from typing import Callable, Optional, Dict, List, Any


class FileSignature:
    """Represents a recognized file signature and its carving rules."""

    def __init__(
        self,
        name: str,
        extension: str,
        category: str,
        mime_type: str,
        header: bytes,
        footer: Optional[bytes] = None,
        header_offset: int = 0,
        min_size: int = 64,
        max_size: int = 100 * 1024 * 1024,  # 100 MB default max
        size_calculator: Optional[Callable[[bytes, int], Optional[int]]] = None,
        validator: Optional[Callable[[bytes], float]] = None,
    ):
        self.name = name
        self.extension = extension
        self.category = category
        self.mime_type = mime_type
        self.header = header
        self.footer = footer
        self.header_offset = header_offset
        self.min_size = min_size
        self.max_size = max_size
        self.size_calculator = size_calculator
        self.validator = validator


# --- Size Calculators & Parsers ---

def calc_png_size(data: bytes, start_offset: int) -> Optional[int]:
    """Calculate exact PNG size by parsing chunk lengths until IEND."""
    data_len = len(data)
    idx = start_offset + 8  # Skip 8-byte PNG signature
    while idx + 8 <= data_len:
        try:
            chunk_length = struct.unpack(">I", data[idx:idx + 4])[0]
            chunk_type = data[idx + 4:idx + 8]
            idx += 8 + chunk_length + 4  # length + type + data + 4 bytes CRC
            if chunk_type == b"IEND":
                return idx - start_offset
            if chunk_length > 50 * 1024 * 1024:  # Sanity check: individual chunk > 50MB is unlikely
                break
        except Exception:
            break
    return None


def calc_bmp_size(data: bytes, start_offset: int) -> Optional[int]:
    """Calculate BMP file size from offset 2 (4 bytes little-endian)."""
    if len(data) >= start_offset + 6:
        try:
            size = struct.unpack("<I", data[start_offset + 2:start_offset + 6])[0]
            if 14 <= size <= 100 * 1024 * 1024:
                return size
        except Exception:
            pass
    return None


def calc_riff_size(data: bytes, start_offset: int) -> Optional[int]:
    """Calculate RIFF file size (WAV, WEBP, AVI) from offset 4 (4 bytes little-endian + 8)."""
    if len(data) >= start_offset + 8:
        try:
            riff_len = struct.unpack("<I", data[start_offset + 4:start_offset + 8])[0]
            total_size = riff_len + 8
            if 12 <= total_size <= 250 * 1024 * 1024:
                return total_size
        except Exception:
            pass
    return None


def calc_sqlite_size(data: bytes, start_offset: int) -> Optional[int]:
    """Calculate SQLite database size from header: page_size * page_count."""
    if len(data) >= start_offset + 32:
        try:
            page_size = struct.unpack(">H", data[start_offset + 16:start_offset + 18])[0]
            if page_size == 1:
                page_size = 65536
            page_count = struct.unpack(">I", data[start_offset + 28:start_offset + 32])[0]
            if 512 <= page_size <= 65536 and 1 <= page_count <= 10_000_000:
                total_size = page_size * page_count
                return total_size
        except Exception:
            pass
    return None


def calc_zip_size(data: bytes, start_offset: int) -> Optional[int]:
    """Scan for End of Central Directory record (EOCD: 50 4B 05 06)."""
    eocd_sig = b"PK\x05\x06"
    sub = data[start_offset:start_offset + min(150 * 1024 * 1024, len(data) - start_offset)]
    idx = sub.rfind(eocd_sig)
    if idx != -1:
        if idx + 22 <= len(sub):
            comment_len = struct.unpack("<H", sub[idx + 20:idx + 22])[0]
            return idx + 22 + comment_len
    return None


def calc_mp4_size(data: bytes, start_offset: int) -> Optional[int]:
    """Parse top-level MP4 / MOV atom boxes to find total file size."""
    data_len = len(data)
    idx = start_offset
    total_len = 0
    box_count = 0
    while idx + 8 <= data_len and box_count < 200:
        try:
            box_len = struct.unpack(">I", data[idx:idx + 4])[0]
            box_type = data[idx + 4:idx + 8]
            if box_len == 1:  # 64-bit extended size
                if idx + 16 > data_len:
                    break
                box_len = struct.unpack(">Q", data[idx + 8:idx + 16])[0]
            elif box_len == 0:  # Box extends to EOF
                break
            if box_len < 8 or box_len > 500 * 1024 * 1024:
                break
            idx += box_len
            total_len = idx - start_offset
            box_count += 1
            if box_type in (b"moov", b"mdat") and idx >= data_len:
                break
        except Exception:
            break
    if total_len > 0 and box_count > 0:
        return total_len
    return None


def calc_jpeg_size(data: bytes, start_offset: int) -> Optional[int]:
    """Find the JPEG EOI marker (FF D9)."""
    eoi = b"\xFF\xD9"
    sub = data[start_offset:start_offset + min(50 * 1024 * 1024, len(data) - start_offset)]
    idx = sub.rfind(eoi)
    if idx != -1:
        return idx + 2
    return None


def calc_pdf_size(data: bytes, start_offset: int) -> Optional[int]:
    """Find the trailing %%EOF marker in PDF."""
    eof_marker = b"%%EOF"
    sub = data[start_offset:start_offset + min(80 * 1024 * 1024, len(data) - start_offset)]
    idx = sub.rfind(eof_marker)
    if idx != -1:
        end = idx + 5
        while end < len(sub) and sub[end:end + 1] in (b"\r", b"\n", b" ", b"\t"):
            end += 1
        return end
    return None


# --- Integrity Validators ---

def validate_jpeg(raw: bytes) -> float:
    if len(raw) < 100:
        return 0.1
    if not (raw.startswith(b"\xFF\xD8\xFF")):
        return 0.0
    score = 0.5
    if b"\xFF\xC0" in raw or b"\xFF\xC2" in raw:  # Baseline / Progressive SOF
        score += 0.3
    if raw.endswith(b"\xFF\xD9") or b"\xFF\xD9" in raw[-128:]:
        score += 0.2
    return min(1.0, score)


def validate_png(raw: bytes) -> float:
    if len(raw) < 64:
        return 0.1
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return 0.0
    score = 0.5
    if b"IHDR" in raw[:32]:
        score += 0.2
    if b"IEND" in raw[-32:]:
        score += 0.3
    return min(1.0, score)


def validate_pdf(raw: bytes) -> float:
    if len(raw) < 128:
        return 0.1
    if not raw.startswith(b"%PDF-"):
        return 0.0
    score = 0.5
    if b"obj" in raw and b"endobj" in raw:
        score += 0.25
    if b"%%EOF" in raw[-256:]:
        score += 0.25
    return min(1.0, score)


def validate_sqlite(raw: bytes) -> float:
    if len(raw) < 512:
        return 0.1
    if not raw.startswith(b"SQLite format 3\x00"):
        return 0.0
    return 1.0


def validate_zip(raw: bytes) -> float:
    if len(raw) < 30:
        return 0.1
    if not raw.startswith(b"PK\x03\x04"):
        return 0.0
    score = 0.6
    if b"PK\x05\x06" in raw[-1024:]:
        score += 0.4
    return min(1.0, score)


# --- Master Signature Registry ---

SIGNATURES: List[FileSignature] = [
    # Images
    FileSignature(
        name="JPEG Image",
        extension="jpg",
        category="Images",
        mime_type="image/jpeg",
        header=b"\xFF\xD8\xFF",
        footer=b"\xFF\xD9",
        min_size=256,
        max_size=40 * 1024 * 1024,
        size_calculator=calc_jpeg_size,
        validator=validate_jpeg,
    ),
    FileSignature(
        name="PNG Image",
        extension="png",
        category="Images",
        mime_type="image/png",
        header=b"\x89PNG\r\n\x1a\n",
        footer=b"IEND\xAE\x42\x60\x82",
        min_size=64,
        max_size=50 * 1024 * 1024,
        size_calculator=calc_png_size,
        validator=validate_png,
    ),
    FileSignature(
        name="GIF Image",
        extension="gif",
        category="Images",
        mime_type="image/gif",
        header=b"GIF89a",
        footer=b"\x00\x3B",
        min_size=32,
        max_size=30 * 1024 * 1024,
    ),
    FileSignature(
        name="GIF Image (Legacy)",
        extension="gif",
        category="Images",
        mime_type="image/gif",
        header=b"GIF87a",
        footer=b"\x00\x3B",
        min_size=32,
        max_size=30 * 1024 * 1024,
    ),
    FileSignature(
        name="BMP Bitmap",
        extension="bmp",
        category="Images",
        mime_type="image/bmp",
        header=b"BM",
        min_size=54,
        max_size=60 * 1024 * 1024,
        size_calculator=calc_bmp_size,
    ),
    FileSignature(
        name="WEBP Image",
        extension="webp",
        category="Images",
        mime_type="image/webp",
        header=b"RIFF",
        min_size=32,
        max_size=30 * 1024 * 1024,
        size_calculator=calc_riff_size,
        validator=lambda raw: 1.0 if len(raw) >= 12 and raw[8:12] == b"WEBP" else 0.0,
    ),


    # Documents
    FileSignature(
        name="PDF Document",
        extension="pdf",
        category="Documents",
        mime_type="application/pdf",
        header=b"%PDF-",
        footer=b"%%EOF",
        min_size=128,
        max_size=150 * 1024 * 1024,
        size_calculator=calc_pdf_size,
        validator=validate_pdf,
    ),
    FileSignature(
        name="ZIP / Office Archive",
        extension="zip",
        category="Archives",
        mime_type="application/zip",
        header=b"PK\x03\x04",
        footer=b"PK\x05\x06",
        min_size=30,
        max_size=300 * 1024 * 1024,
        size_calculator=calc_zip_size,
        validator=validate_zip,
    ),
    FileSignature(
        name="7-Zip Archive",
        extension="7z",
        category="Archives",
        mime_type="application/x-7z-compressed",
        header=b"7z\xBC\xAF\x27\x1C",
        min_size=32,
        max_size=500 * 1024 * 1024,
    ),
    FileSignature(
        name="GZIP Archive",
        extension="gz",
        category="Archives",
        mime_type="application/gzip",
        header=b"\x1F\x8B\x08",
        min_size=20,
        max_size=200 * 1024 * 1024,
    ),
    FileSignature(
        name="RAR Archive",
        extension="rar",
        category="Archives",
        mime_type="application/x-rar-compressed",
        header=b"Rar!\x1A\x07",
        min_size=20,
        max_size=300 * 1024 * 1024,
    ),

    # Databases
    FileSignature(
        name="SQLite Database",
        extension="db",
        category="Databases",
        mime_type="application/vnd.sqlite3",
        header=b"SQLite format 3\x00",
        min_size=512,
        max_size=1024 * 1024 * 1024,  # 1 GB
        size_calculator=calc_sqlite_size,
        validator=validate_sqlite,
    ),

    # Media (Audio / Video)
    FileSignature(
        name="MP4 / MOV Video",
        extension="mp4",
        category="Media",
        mime_type="video/mp4",
        header=b"ftyp",
        header_offset=4,
        min_size=128,
        max_size=500 * 1024 * 1024,
        size_calculator=calc_mp4_size,
    ),
    FileSignature(
        name="WAV Audio",
        extension="wav",
        category="Media",
        mime_type="audio/wav",
        header=b"RIFF",
        min_size=44,
        max_size=200 * 1024 * 1024,
        size_calculator=calc_riff_size,
        validator=lambda raw: 1.0 if len(raw) >= 12 and raw[8:12] == b"WAVE" else 0.0,
    ),
    FileSignature(
        name="AVI Video",
        extension="avi",
        category="Media",
        mime_type="video/x-msvideo",
        header=b"RIFF",
        min_size=128,
        max_size=500 * 1024 * 1024,
        size_calculator=calc_riff_size,
        validator=lambda raw: 1.0 if len(raw) >= 12 and raw[8:12] == b"AVI " else 0.0,
    ),
    FileSignature(
        name="MP3 Audio (ID3)",
        extension="mp3",
        category="Media",
        mime_type="audio/mpeg",
        header=b"ID3",
        min_size=128,
        max_size=100 * 1024 * 1024,
    ),
    FileSignature(
        name="FLAC Audio",
        extension="flac",
        category="Media",
        mime_type="audio/flac",
        header=b"fLaC",
        min_size=128,
        max_size=100 * 1024 * 1024,
    ),
    FileSignature(
        name="Matroska / WebM Video",
        extension="mkv",
        category="Media",
        mime_type="video/x-matroska",
        header=b"\x1A\x45\xDF\xA3",
        min_size=128,
        max_size=500 * 1024 * 1024,
    ),

    # Executables / Binaries
    FileSignature(
        name="ELF Executable",
        extension="elf",
        category="Executables",
        mime_type="application/x-executable",
        header=b"\x7FELF",
        min_size=128,
        max_size=150 * 1024 * 1024,
    ),
    FileSignature(
        name="Windows PE / EXE",
        extension="exe",
        category="Executables",
        mime_type="application/x-dosexec",
        header=b"MZ",
        min_size=128,
        max_size=150 * 1024 * 1024,
    ),
]


def detect_office_variant(raw_zip: bytes) -> str:
    """Refine ZIP archive extension if it is an Office Open XML document."""
    if b"[Content_Types].xml" in raw_zip[:2048] or b"word/" in raw_zip[:4096]:
        return "docx"
    if b"xl/" in raw_zip[:4096] or b"worksheets/" in raw_zip[:4096]:
        return "xlsx"
    if b"ppt/" in raw_zip[:4096]:
        return "pptx"
    if b"META-INF/MANIFEST.MF" in raw_zip[:2048]:
        return "jar"
    return "zip"


def get_signatures_by_category(category: Optional[str] = None) -> List[FileSignature]:
    """Retrieve file signatures, optionally filtered by category."""
    if not category or category.lower() == "all":
        return list(SIGNATURES)
    return [s for s in SIGNATURES if s.category.lower() == category.lower()]
