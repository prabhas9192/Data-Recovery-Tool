"""
Sample forensic disk image generator.
Creates simulated disk images populated with partition tables
and deliberately embedded files (PNG, JPEG, PDF, SQLite, ZIP, WAV, BMP)
for verification and demonstration without requiring physical hardware.
"""

from __future__ import annotations
import os
import struct
import io
import zipfile
import sqlite3
from typing import Dict, Any


def create_minimal_png() -> bytes:
    """Generate a minimal valid 1x1 PNG image."""
    # 1x1 red PNG
    return bytes([
        0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A,  # Signature
        0x00, 0x00, 0x00, 0x0D,  # IHDR length (13)
        0x49, 0x48, 0x44, 0x52,  # IHDR
        0x00, 0x00, 0x00, 0x01,  # Width: 1
        0x00, 0x00, 0x00, 0x01,  # Height: 1
        0x08, 0x02, 0x00, 0x00, 0x00,  # 8-bit truecolor
        0x90, 0x77, 0x53, 0xDE,  # CRC
        0x00, 0x00, 0x00, 0x0C,  # IDAT length (12)
        0x49, 0x44, 0x41, 0x54,  # IDAT
        0x08, 0xD7, 0x63, 0xF8, 0xCF, 0xC0, 0x00, 0x00, 0x03, 0x01, 0x01, 0x00,
        0x18, 0xDD, 0x8D, 0xB0,  # CRC
        0x00, 0x00, 0x00, 0x00,  # IEND length (0)
        0x49, 0x45, 0x4E, 0x44,  # IEND
        0xAE, 0x42, 0x60, 0x82   # CRC
    ])


def create_minimal_jpeg() -> bytes:
    """Generate a minimal valid 1x1 JPEG image."""
    return bytes([
        0xFF, 0xD8, 0xFF, 0xE0, 0x00, 0x10, 0x4A, 0x46, 0x49, 0x46, 0x00, 0x01,
        0x01, 0x01, 0x00, 0x48, 0x00, 0x48, 0x00, 0x00, 0xFF, 0xDB, 0x00, 0x43,
        0x00, 0x08, 0x06, 0x06, 0x07, 0x06, 0x05, 0x08, 0x07, 0x07, 0x07, 0x09,
        0x09, 0x08, 0x0A, 0x0C, 0x14, 0x0D, 0x0C, 0x0B, 0x0B, 0x0C, 0x19, 0x12,
        0x13, 0x0F, 0x14, 0x1D, 0x1A, 0x1F, 0x1E, 0x1D, 0x1A, 0x1C, 0x1C, 0x20,
        0x24, 0x2E, 0x27, 0x20, 0x22, 0x2C, 0x23, 0x1C, 0x1C, 0x28, 0x37, 0x29,
        0x2C, 0x30, 0x31, 0x34, 0x34, 0x34, 0x1F, 0x27, 0x39, 0x3D, 0x38, 0x32,
        0x3C, 0x2E, 0x33, 0x34, 0x32, 0xFF, 0xC0, 0x00, 0x0B, 0x08, 0x00, 0x01,
        0x00, 0x01, 0x01, 0x01, 0x11, 0x00, 0xFF, 0xC4, 0x00, 0x1F, 0x00, 0x00,
        0x01, 0x05, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08,
        0x09, 0x0A, 0x0B, 0xFF, 0xDA, 0x00, 0x08, 0x01, 0x01, 0x00, 0x00, 0x3F,
        0x00, 0x7F, 0x00, 0xFF, 0xD9
    ])


def create_minimal_pdf() -> bytes:
    """Generate a minimal valid PDF document."""
    pdf_content = (
        b"%PDF-1.4\n"
        b"1 0 obj <</Type /Catalog /Pages 2 0 R>> endobj\n"
        b"2 0 obj <</Type /Pages /Kids [3 0 R] /Count 1>> endobj\n"
        b"3 0 obj <</Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R>> endobj\n"
        b"4 0 obj <</Length 44>> stream\n"
        b"BT /F1 12 Tf 100 700 Td (Forensic Recovery Test) Tj ET\n"
        b"endstream\nendobj\n"
        b"xref\n0 5\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n"
        b"0000000115 00000 n \n0000000206 00000 n \n"
        b"trailer <</Size 5 /Root 1 0 R>>\n"
        b"startxref\n300\n%%EOF\n"
    )
    return pdf_content


def create_minimal_sqlite() -> bytes:
    """Generate a small valid SQLite database in memory."""
    conn = sqlite3.connect(":memory:")
    cur = conn.cursor()
    cur.execute("CREATE TABLE evidence (id INTEGER PRIMARY KEY, item TEXT, status TEXT);")
    cur.execute("INSERT INTO evidence VALUES (1, 'Disk Sector 512', 'Intact');")
    cur.execute("INSERT INTO evidence VALUES (2, 'Carved Artifact', 'Verified');")
    conn.commit()
    data = conn.serialize()
    conn.close()
    return data


def create_minimal_zip() -> bytes:
    """Generate a small valid ZIP archive in memory."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("evidence_log.txt", "Forensic Data Recovery Case Log #8921\nIntegrity: OK\n")
        zf.writestr("notes.csv", "timestamp,sector,status\n2026-11-02,0x2000,verified\n")
    return buf.getvalue()


def create_minimal_wav() -> bytes:
    """Generate a minimal valid 1-second silence WAV file."""
    sample_rate = 8000
    num_samples = 8000
    data_size = num_samples * 2  # 16-bit mono
    riff_size = 36 + data_size

    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        riff_size,
        b"WAVE",
        b"fmt ",
        16,  # Subchunk1Size
        1,   # AudioFormat (PCM)
        1,   # NumChannels (Mono)
        sample_rate,
        sample_rate * 2,  # ByteRate
        2,   # BlockAlign
        16,  # BitsPerSample
        b"data",
        data_size,
    )
    return header + (b"\x00" * data_size)


def create_sample_disk_image(
    output_path: str,
    size_mb: int = 16,
) -> Dict[str, Any]:
    """
    Generate a full simulated raw disk image with MBR partition table
    and carved file payloads embedded at specific sector offsets.
    """
    total_bytes = size_mb * 1024 * 1024
    sector_size = 512
    total_sectors = total_bytes // sector_size

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    # 1. Create MBR Sector (Sector 0)
    mbr = bytearray(sector_size)
    # Boot code filler
    mbr[0:4] = b"\xFA\x31\xC0\x8E"

    # Partition 1: Linux Native (offset 446)
    # Status: 0x80 (bootable), Type: 0x83, Start LBA: 2048, Sectors: total_sectors - 2048
    part1_start = 2048
    part1_sectors = total_sectors - part1_start
    mbr[446] = 0x80  # Bootable
    mbr[446 + 4] = 0x83  # Linux native
    struct.pack_into("<I", mbr, 446 + 8, part1_start)
    struct.pack_into("<I", mbr, 446 + 12, part1_sectors)

    # Boot signature 0x55AA at offset 510
    mbr[510] = 0x55
    mbr[511] = 0xAA

    # 2. Prepare embedded file payloads
    payloads = [
        ("test_photo.jpg", 100 * sector_size, create_minimal_jpeg()),
        ("logo.png", 250 * sector_size, create_minimal_png()),
        ("confidential.pdf", 500 * sector_size, create_minimal_pdf()),
        ("audit.db", 1000 * sector_size, create_minimal_sqlite()),
        ("archive.zip", 2500 * sector_size, create_minimal_zip()),
        ("audio_memo.wav", 4000 * sector_size, create_minimal_wav()),
    ]

    with open(output_path, "wb") as f:
        # Write MBR
        f.write(mbr)

        # Fill remaining with simulated unallocated space up to file locations
        current_pos = sector_size

        for filename, offset, data in payloads:
            if offset > current_pos:
                # Write filler (e.g. zeros or subtle patterned filler)
                fill_len = offset - current_pos
                f.write(b"\x00" * fill_len)
                current_pos = offset

            f.write(data)
            current_pos += len(data)

        # Pad out to full requested size
        if current_pos < total_bytes:
            f.write(b"\x00" * (total_bytes - current_pos))

    return {
        "image_path": output_path,
        "size_bytes": total_bytes,
        "size_mb": size_mb,
        "sectors": total_sectors,
        "embedded_payloads": [
            {"filename": p[0], "offset": p[1], "size": len(p[2])} for p in payloads
        ],
    }
