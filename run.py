#!/usr/bin/env python3
"""
Universal Entrypoint for Data Recovery Tool.
Supports Desktop GUI, Headless Web Server, and CLI modes.
"""

from __future__ import annotations
import sys
import os
import argparse
import webbrowser

# Ensure package is on python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Data Recovery Tool - Forensic Carving, Sector Inspection & Disk Imaging"
    )
    parser.add_argument("--web", action="store_true", help="Run as standalone web server without Qt desktop window")
    parser.add_argument("--port", type=int, default=8080, help="Port for the HTTP server (default 8080)")
    parser.add_argument("--host", default="127.0.0.1", help="Host address for HTTP server")
    parser.add_argument("--open-browser", action="store_true", help="Open default web browser automatically")
    parser.add_argument("--cli", nargs=argparse.REMAINDER, help="Forward commands to command-line interface")

    args, unknown = parser.parse_known_args()

    # CLI Forwarding
    if args.cli is not None or (unknown and unknown[0] in ("scan", "inspect", "hex", "image", "demo")):
        from datarecover.cli import main as cli_main
        sys.argv = [sys.argv[0]] + (args.cli if args.cli is not None else unknown)
        cli_main()
        return

    # Web-only Server Mode
    if args.web:
        from datarecover.web.server import run_server
        server = run_server(args.host, args.port)
        url = f"http://{args.host}:{args.port}"
        print(f"[*] Data Recovery Tool Server running at: {url}")
        print("[*] Press Ctrl+C to terminate.")

        if args.open_browser:
            webbrowser.open(url)

        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\n[*] Server shutdown.")
            server.shutdown()
        return

    # Desktop GUI Mode (Default)
    try:
        from desktop import launch_desktop
        launch_desktop(port=args.port)
    except Exception as e:
        print(f"[!] Desktop GUI failed ({e}). Falling back to Web Server mode...")
        from datarecover.web.server import run_server
        server = run_server(args.host, args.port)
        url = f"http://{args.host}:{args.port}"
        print(f"[*] Data Recovery Tool Server running at: {url}")
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            server.shutdown()


if __name__ == "__main__":
    main()
