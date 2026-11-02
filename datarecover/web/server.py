"""
Zero-dependency REST API and static HTTP server for Data Recovery Tool.
Provides real-time endpoints for scanning, hex analysis, imaging, and file recovery.
"""

from __future__ import annotations
import os
import sys
import json
import time
import mimetypes
import urllib.parse
from http.server import HTTPServer, ThreadingHTTPServer, BaseHTTPRequestHandler
from typing import Optional, Dict, Any

from ..signatures import SIGNATURES, get_signatures_by_category
from ..carver import CarverScanner, CarvedFile
from ..devices import get_all_storage_targets
from ..partitions import inspect_storage_target
from ..hexviewer import read_sector_view, search_pattern_in_target
from ..imager import DiskImager
from ..sample_generator import create_sample_disk_image
from ..reporter import generate_html_report, generate_json_report, generate_csv_report
from ..filemanager import list_directory, get_quick_access_locations

# Shared Global State
scanner_instance: Optional[CarverScanner] = None
imager_instance: Optional[DiskImager] = None
latest_recovered_files: list[Dict[str, Any]] = []


class RecoveryAPIHandler(BaseHTTPRequestHandler):
    """HTTP Request Handler providing REST endpoints and static file serving."""

    server_version = "DataRecoverServer/1.0"

    def _send_json(self, data: Any, status: int = 200) -> None:
        raw = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(raw)

    def _send_error(self, message: str, status: int = 400) -> None:
        self._send_json({"error": message, "success": False}, status=status)

    def _read_body_json(self) -> Dict[str, Any]:
        try:
            content_length = int(self.headers.get("Content-Length", 0))
            if content_length > 0:
                raw_data = self.rfile.read(content_length).decode("utf-8")
                return json.loads(raw_data)
        except Exception:
            pass
        return {}

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS, HEAD")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_HEAD(self) -> None:
        self.do_GET()


    def do_GET(self) -> None:
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path
        query = urllib.parse.parse_qs(parsed_url.query)

        # API Endpoints
        if path == "/api/fs/browse":
            target_path = query.get("path", [None])[0]
            sort_by = query.get("sort", ["name"])[0]
            order = query.get("order", ["asc"])[0]
            show_hidden = query.get("hidden", ["0"])[0] in ("1", "true")
            res = list_directory(target_path, sort_by=sort_by, order=order, show_hidden=show_hidden)
            self._send_json(res)
            return

        if path == "/api/fs/quick_access":
            locs = get_quick_access_locations()
            self._send_json({"locations": locs})
            return

        if path == "/api/fs/file":
            file_path = query.get("path", [None])[0]
            if not file_path or not os.path.exists(file_path) or not os.path.isfile(file_path):
                self._send_error("File not found", status=404)
                return

            try:
                stat = os.stat(file_path)
                mime, _ = mimetypes.guess_type(file_path)
                mime = mime or "application/octet-stream"

                max_read = 5 * 1024 * 1024  # Max 5MB preview
                with open(file_path, "rb") as f:
                    content = f.read(max_read)

                self.send_response(200)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(len(content)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(content)
                return
            except Exception as e:
                self._send_error(str(e), status=500)
                return

        if path == "/api/devices":
            extra_dir = query.get("dir", [None])[0]
            data = get_all_storage_targets(extra_dir)
            self._send_json(data)
            return

        if path == "/api/signatures":
            sigs = [
                {
                    "name": s.name,
                    "extension": s.extension,
                    "category": s.category,
                    "mime_type": s.mime_type,
                    "min_size": s.min_size,
                    "max_size": s.max_size,
                }
                for s in SIGNATURES
            ]
            self._send_json({"signatures": sigs, "total": len(sigs)})
            return

        if path == "/api/scan/status":
            global scanner_instance
            if scanner_instance:
                self._send_json(scanner_instance.get_status())
            else:
                self._send_json({
                    "state": "idle",
                    "bytes_scanned": 0,
                    "total_bytes": 0,
                    "progress_pct": 0,
                    "found_count": 0,
                    "category_counts": {},
                })
            return

        if path == "/api/scan/results":
            if not scanner_instance:
                self._send_json({"total": 0, "files": []})
                return

            category = query.get("category", [None])[0]
            search = query.get("search", [None])[0]
            offset = int(query.get("offset", [0])[0])
            limit = int(query.get("limit", [50])[0])

            results = scanner_instance.get_results(category=category, search=search, offset=offset, limit=limit)
            self._send_json(results)
            return

        if path == "/api/file/preview":
            file_id = query.get("id", [None])[0]
            if not file_id or not scanner_instance:
                self._send_error("Missing file ID or no active scan")
                return

            raw_bytes = scanner_instance.read_file_preview(file_id, max_bytes=2 * 1024 * 1024)
            if raw_bytes is None:
                self._send_error("File not found or unreadable", status=404)
                return

            # Find matching file metadata
            meta = next((f for f in scanner_instance.found_files if f.id == file_id), None)
            mime = meta.mime_type if meta else "application/octet-stream"

            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(raw_bytes)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(raw_bytes)
            return

        if path == "/api/hex":
            target = query.get("target", [None])[0]
            if not target:
                self._send_error("Target path required")
                return

            offset_str = query.get("offset", ["0"])[0]
            offset = int(offset_str, 0) if offset_str.startswith("0x") else int(offset_str)
            length = int(query.get("length", [512])[0])
            sector_size = int(query.get("sector_size", [512])[0])

            res = read_sector_view(target, offset=offset, length=length, sector_size=sector_size)
            self._send_json(res)
            return

        if path == "/api/partitions":
            target = query.get("target", [None])[0]
            if not target:
                self._send_error("Target path required")
                return
            res = inspect_storage_target(target)
            self._send_json(res)
            return

        if path == "/api/image/status":
            global imager_instance
            if imager_instance:
                self._send_json(imager_instance.get_status())
            else:
                self._send_json({
                    "state": "idle",
                    "bytes_written": 0,
                    "total_bytes": 0,
                    "progress_pct": 0,
                    "speed_bps": 0,
                })
            return

        if path == "/api/report":
            fmt = query.get("format", ["html"])[0].lower()
            global latest_recovered_files
            session_info = scanner_instance.get_status() if scanner_instance else {}

            if fmt == "json":
                out = generate_json_report(session_info, latest_recovered_files)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Disposition", 'attachment; filename="recovery_report.json"')
                self.end_headers()
                self.wfile.write(out.encode("utf-8"))
            elif fmt == "csv":
                out = generate_csv_report(latest_recovered_files)
                self.send_response(200)
                self.send_header("Content-Type", "text/csv")
                self.send_header("Content-Disposition", 'attachment; filename="recovery_report.csv"')
                self.end_headers()
                self.wfile.write(out.encode("utf-8"))
            else:
                out = generate_html_report(session_info, latest_recovered_files)
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(out.encode("utf-8"))
            return

        # Static File Serving
        self._serve_static(path)

    def do_POST(self) -> None:
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path
        body = self._read_body_json()

        global scanner_instance, imager_instance, latest_recovered_files

        if path == "/api/scan/start":
            target = body.get("target")
            if not target or not os.path.exists(target):
                self._send_error(f"Invalid target path: {target}")
                return

            mode = body.get("mode", "deep")
            category = body.get("category", "all")
            sigs = get_signatures_by_category(category)

            if scanner_instance and scanner_instance.state == "running":
                scanner_instance.stop()

            scanner_instance = CarverScanner(target, signatures=sigs, mode=mode)
            scanner_instance.start()
            latest_recovered_files.clear()

            self._send_json({"success": True, "message": "Carving scan started", "target": target, "mode": mode})
            return

        if path == "/api/scan/pause":
            if scanner_instance:
                scanner_instance.pause()
                self._send_json({"success": True, "state": scanner_instance.state})
            else:
                self._send_error("No scan active")
            return

        if path == "/api/scan/resume":
            if scanner_instance:
                scanner_instance.resume()
                self._send_json({"success": True, "state": scanner_instance.state})
            else:
                self._send_error("No scan active")
            return

        if path == "/api/scan/stop":
            if scanner_instance:
                scanner_instance.stop()
                self._send_json({"success": True, "state": scanner_instance.state})
            else:
                self._send_error("No scan active")
            return

        if path == "/api/recover":
            if not scanner_instance:
                self._send_error("No active scan results available")
                return

            dest_dir = body.get("destination", "/home/dell-5520/Recovered_Files")
            file_ids = body.get("file_ids", [])
            category = body.get("category", "all")

            recovered: list[CarvedFile] = []

            if file_ids:
                for fid in file_ids:
                    rec = scanner_instance.extract_file(fid, dest_dir)
                    if rec:
                        recovered.append(rec)
            else:
                recovered = scanner_instance.extract_all(dest_dir, category=category)

            latest_recovered_files = [f.to_dict() for f in recovered]

            self._send_json({
                "success": True,
                "recovered_count": len(recovered),
                "destination": dest_dir,
                "files": latest_recovered_files,
            })
            return

        if path == "/api/hex/search":
            target = body.get("target")
            pattern = body.get("pattern", "")
            is_hex = bool(body.get("is_hex", False))
            start_offset = int(body.get("start_offset", 0))

            if not target or not pattern:
                self._send_error("Target and pattern are required")
                return

            res = search_pattern_in_target(target, pattern=pattern, is_hex=is_hex, start_offset=start_offset)
            self._send_json(res)
            return

        if path == "/api/image/create":
            source = body.get("source")
            dest = body.get("dest")

            if not source or not os.path.exists(source):
                self._send_error(f"Source file/device not found: {source}")
                return
            if not dest:
                self._send_error("Destination path required")
                return

            if imager_instance and imager_instance.state == "running":
                imager_instance.stop()

            imager_instance = DiskImager(source, dest)
            imager_instance.start()
            self._send_json({"success": True, "message": "Disk imaging started", "source": source, "dest": dest})
            return

        if path == "/api/image/stop":
            if imager_instance:
                imager_instance.stop()
                self._send_json({"success": True, "state": imager_instance.state})
            else:
                self._send_error("No imaging task active")
            return

        if path == "/api/demo/create":
            dest = body.get("destination", "samples/demo_disk.img")
            size_mb = int(body.get("size_mb", 16))
            info = create_sample_disk_image(dest, size_mb=size_mb)
            self._send_json({"success": True, "image_info": info})
            return

        self._send_error("Endpoint not found", status=404)

    def _serve_static(self, path: str) -> None:
        """Serve static assets from datarecover/web/static/ directory."""
        static_dir = os.path.join(os.path.dirname(__file__), "static")

        if path in ("", "/"):
            path = "/index.html"

        safe_path = os.path.normpath(path.lstrip("/"))
        file_path = os.path.join(static_dir, safe_path)

        if not os.path.exists(file_path) or not os.path.isfile(file_path):
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"404 Not Found")
            return

        mime_type, _ = mimetypes.guess_type(file_path)
        if not mime_type:
            mime_type = "application/octet-stream"

        try:
            with open(file_path, "rb") as f:
                content = f.read()

            self.send_response(200)
            self.send_header("Content-Type", mime_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(content)
        except Exception as e:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(str(e).encode("utf-8"))

    def log_message(self, format: str, *args: Any) -> None:
        # Suppress noisy HTTP request logging during scanning polls
        return


def run_server(host: str = "127.0.0.1", port: int = 8080) -> HTTPServer:
    """Start and return the multithreaded HTTP server."""
    server_address = (host, port)
    httpd = ThreadingHTTPServer(server_address, RecoveryAPIHandler)
    return httpd
