"""
Partition table (MBR/GPT) and filesystem superblock analysis.
Inspects disk sectors to detect partition layouts, volume types,
cluster sizes, and geometry.
"""

from __future__ import annotations
import struct
from typing import Dict, Any, List, Optional


MBR_PARTITION_TYPES = {
    0x00: "Empty",
    0x01: "FAT12",
    0x04: "FAT16 (<32MB)",
    0x05: "Extended Partition",
    0x06: "FAT16",
    0x07: "NTFS / exFAT",
    0x0B: "FAT32 (CHS)",
    0x0C: "FAT32 (LBA)",
    0x0E: "FAT16 (LBA)",
    0x0F: "Extended (LBA)",
    0x82: "Linux Swap",
    0x83: "Linux Native (ext2/ext3/ext4/btrfs)",
    0x8E: "Linux LVM",
    0xA5: "FreeBSD",
    0xEE: "GPT Protective MBR",
    0xEF: "EFI System Partition",
}


def parse_mbr(sector_0: bytes) -> Optional[Dict[str, Any]]:
    """Parse Master Boot Record (MBR) from sector 0 (512 bytes)."""
    if len(sector_0) < 512:
        return None

    # Check boot signature 0x55AA at offset 510
    if sector_0[510:512] != b"\x55\xAA":
        return None

    partitions: List[Dict[str, Any]] = []
    # 4 partition entries of 16 bytes starting at offset 446 (0x1BE)
    for i in range(4):
        offset = 446 + (i * 16)
        entry = sector_0[offset:offset + 16]

        status = entry[0]
        type_code = entry[4]
        if type_code == 0x00:
            continue

        start_lba = struct.unpack("<I", entry[8:12])[0]
        sector_count = struct.unpack("<I", entry[12:16])[0]
        size_bytes = sector_count * 512

        partitions.append({
            "index": i + 1,
            "bootable": status == 0x80,
            "type_code": hex(type_code),
            "type_name": MBR_PARTITION_TYPES.get(type_code, f"Unknown (0x{type_code:02X})"),
            "start_lba": start_lba,
            "start_offset": start_lba * 512,
            "sector_count": sector_count,
            "size_bytes": size_bytes,
        })

    is_gpt_protective = any(p.get("type_code") == "0xee" for p in partitions)

    return {
        "scheme": "MBR (Master Boot Record)",
        "is_gpt_protective": is_gpt_protective,
        "valid_signature": True,
        "partition_count": len(partitions),
        "partitions": partitions,
    }


def parse_gpt(sector_1_and_entries: bytes) -> Optional[Dict[str, Any]]:
    """Parse GUID Partition Table (GPT) header from sector 1 (starts at offset 512)."""
    if len(sector_1_and_entries) < 512:
        return None

    # Look for signature 'EFI PART'
    if sector_1_and_entries[:8] != b"EFI PART":
        return None

    try:
        header_size = struct.unpack("<I", sector_1_and_entries[12:16])[0]
        curr_lba = struct.unpack("<Q", sector_1_and_entries[24:32])[0]
        backup_lba = struct.unpack("<Q", sector_1_and_entries[32:40])[0]
        first_usable_lba = struct.unpack("<Q", sector_1_and_entries[40:48])[0]
        last_usable_lba = struct.unpack("<Q", sector_1_and_entries[48:56])[0]
        part_entries_lba = struct.unpack("<Q", sector_1_and_entries[72:80])[0]
        num_part_entries = struct.unpack("<I", sector_1_and_entries[80:84])[0]
        entry_size = struct.unpack("<I", sector_1_and_entries[84:88])[0]

        partitions: List[Dict[str, Any]] = []

        # If partition entries buffer is supplied (after 512 bytes)
        entries_offset = 512
        for i in range(min(num_part_entries, 64)):  # Check first 64 entries
            e_start = entries_offset + (i * entry_size)
            if e_start + entry_size > len(sector_1_and_entries):
                break

            entry = sector_1_and_entries[e_start:e_start + entry_size]
            type_guid = entry[:16]
            if type_guid == b"\x00" * 16:
                continue

            start_lba = struct.unpack("<Q", entry[32:40])[0]
            end_lba = struct.unpack("<Q", entry[40:48])[0]
            sectors = (end_lba - start_lba + 1) if end_lba >= start_lba else 0

            # Partition name UTF-16LE at offset 56 (up to 72 bytes)
            name_raw = entry[56:128]
            name = name_raw.decode("utf-16le", errors="ignore").rstrip("\x00")

            partitions.append({
                "index": i + 1,
                "name": name or f"Partition {i+1}",
                "start_lba": start_lba,
                "end_lba": end_lba,
                "sector_count": sectors,
                "size_bytes": sectors * 512,
            })

        return {
            "scheme": "GPT (GUID Partition Table)",
            "header_size": header_size,
            "current_lba": curr_lba,
            "backup_lba": backup_lba,
            "first_usable_lba": first_usable_lba,
            "last_usable_lba": last_usable_lba,
            "partition_count": len(partitions),
            "partitions": partitions,
        }
    except Exception:
        return None


def detect_filesystem(data: bytes) -> Dict[str, Any]:
    """Inspect boot sectors and superblocks to identify filesystems."""
    data_len = len(data)

    # 1. Ext2 / Ext3 / Ext4 (Superblock at byte 1024)
    if data_len >= 1024 + 64:
        ext_magic = data[1024 + 56:1024 + 58]
        if ext_magic == b"\x53\xEF":  # 0xEF53 little-endian
            inodes_count = struct.unpack("<I", data[1024:1028])[0]
            blocks_count = struct.unpack("<I", data[1024 + 4:1024 + 8])[0]
            log_block_size = struct.unpack("<I", data[1024 + 24:1024 + 28])[0]
            block_size = 1024 << log_block_size
            vol_name = data[1024 + 120:1024 + 136].decode("latin-1", errors="ignore").rstrip("\x00")

            return {
                "detected": True,
                "fstype": "ext4/ext3/ext2",
                "label": vol_name or "Linux Ext",
                "block_size": block_size,
                "total_blocks": blocks_count,
                "total_inodes": inodes_count,
                "volume_size_bytes": blocks_count * block_size,
            }

    # 2. NTFS (OEM ID 'NTFS    ' at offset 3)
    if data_len >= 512 and data[3:11] == b"NTFS    ":
        bps = struct.unpack("<H", data[11:13])[0]
        spc = data[13]
        total_sectors = struct.unpack("<Q", data[40:48])[0]
        mft_cluster = struct.unpack("<Q", data[48:56])[0]

        return {
            "detected": True,
            "fstype": "ntfs",
            "label": "NTFS Volume",
            "bytes_per_sector": bps,
            "sectors_per_cluster": spc,
            "cluster_size": bps * spc,
            "total_sectors": total_sectors,
            "mft_cluster": mft_cluster,
            "volume_size_bytes": total_sectors * bps,
        }

    # 3. FAT32 / FAT16 / FAT12
    if data_len >= 512 and (data[0] in (0xEB, 0xE9)):
        oem = data[3:11].decode("latin-1", errors="ignore").strip()
        fs_str_54 = data[54:62].decode("latin-1", errors="ignore").strip()
        fs_str_82 = data[82:90].decode("latin-1", errors="ignore").strip()

        fat_type = ""
        if "FAT32" in fs_str_82:
            fat_type = "FAT32"
        elif "FAT16" in fs_str_54:
            fat_type = "FAT16"
        elif "FAT12" in fs_str_54:
            fat_type = "FAT12"

        if fat_type:
            bps = struct.unpack("<H", data[11:13])[0]
            spc = data[13]
            reserved_sec = struct.unpack("<H", data[14:16])[0]
            total_sec_16 = struct.unpack("<H", data[19:21])[0]
            total_sec_32 = struct.unpack("<I", data[32:36])[0]
            total_sectors = total_sec_32 if total_sec_32 > 0 else total_sec_16

            return {
                "detected": True,
                "fstype": fat_type.lower(),
                "label": f"{fat_type} Volume ({oem})",
                "bytes_per_sector": bps,
                "sectors_per_cluster": spc,
                "cluster_size": bps * spc,
                "reserved_sectors": reserved_sec,
                "total_sectors": total_sectors,
                "volume_size_bytes": total_sectors * bps,
            }

    # 4. exFAT (OEM ID 'EXFAT   ' at offset 3)
    if data_len >= 512 and data[3:11] == b"EXFAT   ":
        vol_len = struct.unpack("<Q", data[72:80])[0]
        bps_shift = data[108]
        spc_shift = data[109]
        bps = 1 << bps_shift if bps_shift < 31 else 512
        spc = 1 << spc_shift if spc_shift < 31 else 8

        return {
            "detected": True,
            "fstype": "exfat",
            "label": "exFAT Volume",
            "bytes_per_sector": bps,
            "sectors_per_cluster": spc,
            "cluster_size": bps * spc,
            "volume_size_bytes": vol_len * bps,
        }

    return {
        "detected": False,
        "fstype": "unrecognized",
        "label": "Raw / Unknown Structure",
    }


def inspect_storage_target(target_path: str) -> Dict[str, Any]:
    """Inspect partition table and filesystem structure for a target device or image."""
    result: Dict[str, Any] = {
        "target_path": target_path,
        "readable": False,
        "mbr": None,
        "gpt": None,
        "filesystem": None,
        "error": "",
    }

    try:
        with open(target_path, "rb") as f:
            # Read first 16KB (covers sector 0 MBR, sector 1 GPT, and ext superblock at 1024)
            header_data = f.read(16 * 1024)
            result["readable"] = True

            # Check MBR
            if len(header_data) >= 512:
                mbr = parse_mbr(header_data[:512])
                result["mbr"] = mbr

                # Check GPT if MBR is protective or signature matches
                if len(header_data) >= 1024:
                    gpt = parse_gpt(header_data[512:])
                    result["gpt"] = gpt

            # Check filesystem
            result["filesystem"] = detect_filesystem(header_data)

    except Exception as e:
        result["error"] = str(e)

    return result
