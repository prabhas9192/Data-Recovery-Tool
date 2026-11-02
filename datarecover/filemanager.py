"""
File Manager and Directory Explorer Engine.
Provides high-performance directory listing, metadata inspection,
disk usage analysis, and content streaming for the file manager interface.
"""

from __future__ import annotations
import os
import shutil
import mimetypes
from datetime import datetime
from typing import Dict, Any, List, Optional
from .devices import format_bytes, get_block_devices


def get_breadcrumbs(target_path: str) -> List[Dict[str, str]]:
    """Generate structured breadcrumb trail from root to current path."""
    crumbs: List[Dict[str, str]] = []
    norm = os.path.abspath(os.path.expanduser(target_path))
    parts = []
    curr = norm

    while curr and curr != "/":
        parent, name = os.path.split(curr)
        if name:
            parts.append({"name": name, "path": curr})
        curr = parent

    parts.append({"name": "Root", "path": "/"})
    parts.reverse()
    return parts


def get_quick_access_locations() -> List[Dict[str, Any]]:
    """Return standard user quick access directories and mounted drives."""
    home = os.path.expanduser("~")
    standard = [
        {"name": "Home", "path": home, "icon": "home"},
        {"name": "Downloads", "path": os.path.join(home, "Downloads"), "icon": "download"},
        {"name": "Documents", "path": os.path.join(home, "Documents"), "icon": "file-text"},
        {"name": "Desktop", "path": os.path.join(home, "Desktop"), "icon": "monitor"},
        {"name": "Pictures", "path": os.path.join(home, "Pictures"), "icon": "image"},
        {"name": "Recovered Files", "path": os.path.join(home, "Recovered_Files"), "icon": "shield-check"},
        {"name": "File System (Root)", "path": "/", "icon": "hard-drive"},
    ]

    accessible = []
    for loc in standard:
        if os.path.exists(loc["path"]):
            accessible.append(loc)

    # Add detected mounted partitions
    try:
        devs = get_block_devices()
        for d in devs:
            mp = d.get("mountpoint")
            if mp and mp not in ("Unmounted", "[SWAP]") and os.path.exists(mp):
                if not any(a["path"] == mp for a in accessible):
                    accessible.append({
                        "name": d.get("label") or d.get("model") or os.path.basename(mp),
                        "path": mp,
                        "icon": "disc",
                        "size_formatted": d.get("size_formatted"),
                    })
    except Exception:
        pass

    return accessible


def list_directory(
    target_path: str,
    sort_by: str = "name",
    order: str = "asc",
    show_hidden: bool = False,
) -> Dict[str, Any]:
    """Inspect and list folders and files in target directory."""
    raw_path = target_path or os.path.expanduser("~")
    norm_path = os.path.abspath(os.path.expanduser(raw_path))

    if not os.path.exists(norm_path):
        return {
            "error": f"Path does not exist: {norm_path}",
            "current_path": norm_path,
            "folders": [],
            "files": [],
            "total_items": 0,
        }

    if not os.path.isdir(norm_path):
        return {
            "error": f"Path is not a directory: {norm_path}",
            "current_path": norm_path,
            "folders": [],
            "files": [],
            "total_items": 0,
        }

    parent_path = os.path.dirname(norm_path) if norm_path != "/" else None

    # Disk usage
    disk_info = {"total": 0, "used": 0, "free": 0, "percent": 0, "total_formatted": "N/A", "free_formatted": "N/A"}
    try:
        usage = shutil.disk_usage(norm_path)
        disk_info = {
            "total": usage.total,
            "used": usage.used,
            "free": usage.free,
            "percent": round((usage.used / usage.total) * 100, 1) if usage.total > 0 else 0,
            "total_formatted": format_bytes(usage.total),
            "free_formatted": format_bytes(usage.free),
            "used_formatted": format_bytes(usage.used),
        }
    except Exception:
        pass

    folders: List[Dict[str, Any]] = []
    files: List[Dict[str, Any]] = []

    try:
        with os.scandir(norm_path) as it:
            for entry in it:
                if not show_hidden and entry.name.startswith("."):
                    continue

                try:
                    stat = entry.stat(follow_symlinks=False)
                    mtime_str = datetime.fromtimestamp(stat.st_mtime).strftime("%b %d, %Y %H:%M")
                    is_dir = entry.is_dir(follow_symlinks=False)

                    if is_dir:
                        folders.append({
                            "name": entry.name,
                            "path": entry.path,
                            "is_dir": True,
                            "modified": mtime_str,
                            "mtime": stat.st_mtime,
                        })
                    else:
                        ext = os.path.splitext(entry.name)[1].lower().lstrip(".")
                        mime, _ = mimetypes.guess_type(entry.name)
                        files.append({
                            "name": entry.name,
                            "path": entry.path,
                            "is_dir": False,
                            "size": stat.st_size,
                            "size_formatted": format_bytes(stat.st_size),
                            "extension": ext,
                            "mime_type": mime or "application/octet-stream",
                            "modified": mtime_str,
                            "mtime": stat.st_mtime,
                        })
                except (PermissionError, OSError):
                    continue
    except PermissionError:
        return {
            "error": f"Permission denied to access: {norm_path}",
            "current_path": norm_path,
            "parent_path": parent_path,
            "breadcrumbs": get_breadcrumbs(norm_path),
            "disk_usage": disk_info,
            "folders": [],
            "files": [],
            "total_items": 0,
        }

    # Sorting
    reverse = order.lower() == "desc"
    if sort_by == "size":
        files.sort(key=lambda x: x["size"], reverse=reverse)
        folders.sort(key=lambda x: x["name"].lower())
    elif sort_by == "date":
        files.sort(key=lambda x: x["mtime"], reverse=reverse)
        folders.sort(key=lambda x: x["mtime"], reverse=reverse)
    elif sort_by == "type":
        files.sort(key=lambda x: (x["extension"], x["name"].lower()), reverse=reverse)
        folders.sort(key=lambda x: x["name"].lower())
    else:  # name
        folders.sort(key=lambda x: x["name"].lower(), reverse=reverse)
        files.sort(key=lambda x: x["name"].lower(), reverse=reverse)

    return {
        "current_path": norm_path,
        "parent_path": parent_path,
        "breadcrumbs": get_breadcrumbs(norm_path),
        "disk_usage": disk_info,
        "folders": folders,
        "files": files,
        "total_folders": len(folders),
        "total_files": len(files),
        "total_items": len(folders) + len(files),
        "readable": True,
    }
