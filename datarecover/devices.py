"""
Device, partition, and storage image discovery.
Detects physical storage block devices (via lsblk / sysfs),
mounted volumes, and disk image files.
"""

from __future__ import annotations
import os
import json
import subprocess
from typing import List, Dict, Any, Optional


def format_bytes(size: int) -> str:
    """Format bytes into readable human unit (KB, MB, GB, TB)."""
    if size < 0:
        return "0 B"
    for unit in ["B", "KB", "MB", "GB", "TB", "PB"]:
        if size < 1024.0 or unit == "PB":
            return f"{size:.2f} {unit}" if unit != "B" else f"{size} B"
        size /= 1024.0
    return f"{size:.2f} TB"


def get_block_devices() -> List[Dict[str, Any]]:
    """Query system block devices using lsblk."""
    devices: List[Dict[str, Any]] = []

    try:
        proc = subprocess.run(
            ["lsblk", "-J", "-b", "-o", "NAME,PATH,MODEL,SIZE,TYPE,MOUNTPOINTS,FSTYPE,LABEL,RO,RM"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            data = json.loads(proc.stdout)
            raw_devices = data.get("blockdevices", [])

            def flatten_dev(item: Dict[str, Any], parent_name: str = "") -> None:
                path = item.get("path") or f"/dev/{item.get('name')}"
                size = item.get("size") or 0
                mountpoints = [m for m in item.get("mountpoints", []) if m]
                readable = os.access(path, os.R_OK)

                devices.append({
                    "name": item.get("name", ""),
                    "path": path,
                    "model": item.get("model") or ("Partition" if item.get("type") == "part" else "Storage Device"),
                    "size": size,
                    "size_formatted": format_bytes(size),
                    "type": item.get("type", "unknown"),
                    "fstype": item.get("fstype") or "raw/unformatted",
                    "label": item.get("label") or "",
                    "mountpoint": ", ".join(mountpoints) if mountpoints else "Unmounted",
                    "readonly": bool(item.get("ro")),
                    "removable": bool(item.get("rm")),
                    "readable": readable,
                    "is_device": True,
                })

                for child in item.get("children", []):
                    flatten_dev(child, item.get("name", ""))

            for dev in raw_devices:
                flatten_dev(dev)
    except Exception:
        pass

    return devices


def find_disk_images(search_dirs: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Scan directories for disk image files (.img, .raw, .dd, .iso, .vmdk, .bin)."""
    image_extensions = {".img", ".raw", ".dd", ".bin", ".iso", ".vmdk", ".dmg"}
    images: List[Dict[str, Any]] = []

    if search_dirs is None:
        home = os.path.expanduser("~")
        search_dirs = [
            os.path.join(home, "Downloads"),
            os.path.join(home, "Documents"),
            os.path.join(home, "Desktop"),
            "/tmp",
            os.getcwd(),
        ]

    seen_paths = set()

    for directory in search_dirs:
        if not os.path.exists(directory) or not os.path.isdir(directory):
            continue

        try:
            for entry in os.scandir(directory):
                if entry.is_file():
                    ext = os.path.splitext(entry.name)[1].lower()
                    if ext in image_extensions and entry.path not in seen_paths:
                        seen_paths.add(entry.path)
                        try:
                            stat = entry.stat()
                            images.append({
                                "name": entry.name,
                                "path": entry.path,
                                "model": f"Disk Image ({ext.lstrip('.').upper()})",
                                "size": stat.st_size,
                                "size_formatted": format_bytes(stat.st_size),
                                "type": "disk_image",
                                "fstype": "disk image file",
                                "label": entry.name,
                                "mountpoint": "N/A",
                                "readonly": False,
                                "removable": False,
                                "readable": os.access(entry.path, os.R_OK),
                                "is_device": False,
                            })
                        except Exception:
                            pass
        except Exception:
            continue

    return images


def get_all_storage_targets(extra_search_dir: Optional[str] = None) -> Dict[str, Any]:
    """Retrieve full catalog of storage devices and available disk images."""
    search_dirs = None
    if extra_search_dir and os.path.isdir(extra_search_dir):
        home = os.path.expanduser("~")
        search_dirs = [
            extra_search_dir,
            os.path.join(home, "Downloads"),
            os.path.join(home, "Documents"),
            "/tmp",
            os.getcwd(),
        ]

    block_devices = get_block_devices()
    disk_images = find_disk_images(search_dirs)

    return {
        "devices": block_devices,
        "images": disk_images,
        "total_targets": len(block_devices) + len(disk_images),
    }
