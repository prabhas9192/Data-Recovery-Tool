"""
Hexadecimal and raw sector inspection engine.
Allows sector-by-sector viewing, jump-to-offset, ASCII interpretation,
and pattern searching across storage targets.
"""

from __future__ import annotations
import os
import re
from typing import Dict, Any, List, Optional


def is_printable_ascii(byte_val: int) -> bool:
    """Check if byte falls in printable ASCII range (32 to 126)."""
    return 32 <= byte_val <= 126


def format_hex_rows(data: bytes, base_offset: int = 0) -> List[Dict[str, Any]]:
    """Format raw bytes into structured 16-byte hex rows."""
    rows: List[Dict[str, Any]] = []
    chunk_size = 16

    for i in range(0, len(data), chunk_size):
        row_bytes = data[i:i + chunk_size]
        row_offset = base_offset + i

        hex_parts: List[str] = []
        ascii_chars: List[str] = []

        for b in row_bytes:
            hex_parts.append(f"{b:02X}")
            ascii_chars.append(chr(b) if is_printable_ascii(b) else ".")

        # Pad row if less than 16 bytes
        padding = 16 - len(row_bytes)
        hex_display_1 = " ".join(hex_parts[:8])
        hex_display_2 = " ".join(hex_parts[8:]) if len(hex_parts) > 8 else ""

        rows.append({
            "offset_dec": row_offset,
            "offset_hex": f"{row_offset:08X}",
            "hex_col1": hex_display_1,
            "hex_col2": hex_display_2,
            "hex_all": " ".join(hex_parts),
            "ascii": "".join(ascii_chars),
            "bytes_count": len(row_bytes),
        })

    return rows


def read_sector_view(
    target_path: str,
    offset: int = 0,
    length: int = 512,
    sector_size: int = 512,
) -> Dict[str, Any]:
    """Read slice from target and return hex view representation."""
    if not os.path.exists(target_path):
        return {
            "error": f"Target path does not exist: {target_path}",
            "rows": [],
            "total_size": 0,
        }

    total_size = 0
    try:
        if os.path.isfile(target_path):
            total_size = os.path.getsize(target_path)
        else:
            with open(target_path, "rb") as f:
                f.seek(0, os.SEEK_END)
                total_size = f.tell()
    except Exception:
        pass

    offset = max(0, min(offset, total_size))
    length = max(16, min(length, 64 * 1024))  # Cap at 64KB per query

    try:
        with open(target_path, "rb") as f:
            f.seek(offset)
            data = f.read(length)

        current_sector = offset // sector_size if sector_size > 0 else 0
        total_sectors = (total_size + sector_size - 1) // sector_size if sector_size > 0 else 0

        rows = format_hex_rows(data, offset)

        return {
            "target_path": target_path,
            "offset": offset,
            "offset_hex": f"0x{offset:08X}",
            "length": len(data),
            "total_size": total_size,
            "current_sector": current_sector,
            "total_sectors": total_sectors,
            "sector_size": sector_size,
            "rows": rows,
            "error": "",
        }
    except Exception as e:
        return {
            "error": str(e),
            "rows": [],
            "total_size": total_size,
        }


def search_pattern_in_target(
    target_path: str,
    pattern: str,
    is_hex: bool = False,
    max_matches: int = 50,
    start_offset: int = 0,
    max_search_bytes: int = 100 * 1024 * 1024,  # Cap at 100MB per search request
) -> Dict[str, Any]:
    """Search for hex byte pattern or ASCII string across target storage."""
    if not os.path.exists(target_path):
        return {"error": f"Target not found: {target_path}", "matches": []}

    target_bytes: bytes = b""
    if is_hex:
        clean_hex = re.sub(r"[^0-9a-fA-F]", "", pattern)
        if len(clean_hex) % 2 != 0:
            return {"error": "Invalid hex pattern (odd number of hex digits)", "matches": []}
        try:
            target_bytes = bytes.fromhex(clean_hex)
        except Exception as e:
            return {"error": f"Invalid hex: {e}", "matches": []}
    else:
        target_bytes = pattern.encode("utf-8")

    if not target_bytes:
        return {"error": "Search pattern is empty", "matches": []}

    matches: List[Dict[str, Any]] = []
    chunk_size = 1024 * 1024
    overlap = len(target_bytes)

    try:
        with open(target_path, "rb") as f:
            f.seek(start_offset)
            curr = start_offset
            searched = 0

            while searched < max_search_bytes and len(matches) < max_matches:
                f.seek(curr)
                chunk = f.read(chunk_size + overlap)
                if not chunk:
                    break

                pos = 0
                while len(matches) < max_matches:
                    idx = chunk.find(target_bytes, pos)
                    if idx == -1 or idx >= chunk_size:
                        break

                    abs_offset = curr + idx
                    matches.append({
                        "offset": abs_offset,
                        "offset_hex": f"0x{abs_offset:08X}",
                        "sector": abs_offset // 512,
                    })
                    pos = idx + 1

                step = min(chunk_size, len(chunk))
                curr += step
                searched += step
                if len(chunk) < chunk_size + overlap:
                    break

        return {
            "pattern": pattern,
            "is_hex": is_hex,
            "target_bytes_len": len(target_bytes),
            "match_count": len(matches),
            "matches": matches,
            "searched_bytes": searched,
            "error": "",
        }
    except Exception as e:
        return {"error": str(e), "matches": []}
