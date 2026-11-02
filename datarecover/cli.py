"""
Command-line interface (CLI) for Data Recovery Tool.
Supports headless scanning, disk cloning, sector hex viewing,
and server management.
"""

from __future__ import annotations
import sys
import os
import argparse
import time
from .signatures import SIGNATURES, get_signatures_by_category
from .carver import CarverScanner
from .devices import get_all_storage_targets
from .partitions import inspect_storage_target
from .hexviewer import read_sector_view, search_pattern_in_target
from .imager import DiskImager
from .sample_generator import create_sample_disk_image
from .reporter import generate_html_report, generate_csv_report


def cmd_scan(args: argparse.Namespace) -> None:
    """Execute file carving scan on storage target."""
    target = args.target
    if not os.path.exists(target):
        print(f"Error: Target '{target}' does not exist.")
        sys.exit(1)

    sigs = get_signatures_by_category(args.category)
    mode = "quick" if args.quick else "deep"

    print(f"[*] Starting {mode} carving scan on: {target}")
    print(f"[*] Active file signatures: {len(sigs)}")

    scanner = CarverScanner(target, signatures=sigs, mode=mode)
    scanner.start()

    try:
        while scanner.state == "running":
            time.sleep(0.2)
            st = scanner.get_status()
            speed_mb = st["scan_speed_bps"] / (1024 * 1024)
            print(
                f"\rProgress: {st['progress_pct']:.1f}% | "
                f"Scanned: {st['bytes_scanned'] / (1024*1024):.1f} MB | "
                f"Found: {st['found_count']} files | "
                f"Speed: {speed_mb:.1f} MB/s",
                end="",
                flush=True,
            )
    except KeyboardInterrupt:
        print("\n[!] Scan interrupted by user.")
        scanner.stop()

    print()
    st = scanner.get_status()
    print(f"[*] Scan finished. Status: {st['state']}. Total carved files: {st['found_count']}")

    if args.recover:
        dest = args.recover
        print(f"[*] Extracting carved files to: {dest}")
        recovered = scanner.extract_all(dest)
        print(f"[+] Successfully extracted {len(recovered)} files.")

        if args.report:
            html = generate_html_report(st, [r.to_dict() for r in recovered])
            with open(args.report, "w", encoding="utf-8") as f:
                f.write(html)
            print(f"[+] Forensic audit report saved to: {args.report}")


def cmd_inspect(args: argparse.Namespace) -> None:
    """Inspect partition tables and filesystem superblocks."""
    target = args.target
    if not os.path.exists(target):
        print(f"Error: Target '{target}' not found.")
        sys.exit(1)

    print(f"[*] Inspecting target: {target}")
    info = inspect_storage_target(target)

    if info.get("mbr"):
        mbr = info["mbr"]
        print(f"[+] Partition Scheme: {mbr['scheme']}")
        print(f"[+] MBR Partition Count: {mbr['partition_count']}")
        for p in mbr.get("partitions", []):
            boot = " [BOOT]" if p["bootable"] else ""
            print(f"    - Partition {p['index']}: Type {p['type_name']} ({p['type_code']}){boot}, Size: {p['size_bytes'] / (1024*1024):.2f} MB, LBA: {p['start_lba']}")

    if info.get("gpt"):
        gpt = info["gpt"]
        print(f"[+] Partition Scheme: {gpt['scheme']}")
        print(f"[+] GPT Partition Count: {gpt['partition_count']}")
        for p in gpt.get("partitions", []):
            print(f"    - Partition {p['index']}: {p['name']}, Size: {p['size_bytes'] / (1024*1024):.2f} MB, LBA: {p['start_lba']}")

    fs = info.get("filesystem")
    if fs and fs.get("detected"):
        print(f"[+] Filesystem: {fs.get('fstype', '').upper()} (Label: {fs.get('label', 'None')})")
        if "cluster_size" in fs:
            print(f"[+] Cluster Size: {fs['cluster_size']} bytes")
        if "volume_size_bytes" in fs:
            print(f"[+] Volume Size: {fs['volume_size_bytes'] / (1024*1024):.2f} MB")
    else:
        print("[-] No recognized filesystem superblock found at root.")


def cmd_hex(args: argparse.Namespace) -> None:
    """Display hex and ASCII dump of specific sector/offset."""
    target = args.target
    offset = int(args.offset, 0) if isinstance(args.offset, str) and args.offset.startswith("0x") else int(args.offset)
    length = args.length

    res = read_sector_view(target, offset=offset, length=length)
    if res.get("error"):
        print(f"Error: {res['error']}")
        sys.exit(1)

    print(f"Offset: 0x{offset:08X} (Sector {res['current_sector']}/{res['total_sectors']})")
    print("-" * 75)
    for row in res["rows"]:
        print(f"{row['offset_hex']}:  {row['hex_col1']:<23}  {row['hex_col2']:<23} |{row['ascii']}|")


def cmd_image(args: argparse.Namespace) -> None:
    """Clone a source target bit-by-bit to a forensic disk image."""
    imager = DiskImager(args.source, args.dest)
    print(f"[*] Starting bit-by-bit imaging: {args.source} -> {args.dest}")
    imager.start()

    try:
        while imager.state == "running":
            time.sleep(0.2)
            st = imager.get_status()
            speed_mb = st["speed_bps"] / (1024 * 1024)
            print(
                f"\rProgress: {st['progress_pct']:.1f}% | "
                f"Written: {st['bytes_written'] / (1024*1024):.1f} MB | "
                f"Speed: {speed_mb:.1f} MB/s | "
                f"Bad Sectors: {st['bad_sectors_count']}",
                end="",
                flush=True,
            )
    except KeyboardInterrupt:
        print("\n[!] Imaging cancelled.")
        imager.stop()

    print()
    st = imager.get_status()
    print(f"[*] Imaging completed. SHA256: {st['sha256']}")


def cmd_demo(args: argparse.Namespace) -> None:
    """Generate synthetic disk image with sample payloads."""
    out = args.output
    size = args.size
    print(f"[*] Generating {size} MB sample test disk image at: {out}")
    info = create_sample_disk_image(out, size_mb=size)
    print(f"[+] Sample image generated successfully: {info['image_path']}")
    print(f"[+] Embedded payloads: {len(info['embedded_payloads'])} files")


def main() -> None:
    parser = argparse.ArgumentParser(description="Data Recovery Tool - Forensic Carving & Disk Imaging")
    subparsers = parser.add_subparsers(dest="command")

    # scan
    p_scan = subparsers.add_parser("scan", help="Carve files from device or disk image")
    p_scan.add_argument("target", help="Path to drive, partition or raw image")
    p_scan.add_argument("--quick", action="store_true", help="Quick scan (sector aligned)")
    p_scan.add_argument("--category", default="all", help="Filter by category (Images, Documents, Media, etc.)")
    p_scan.add_argument("--recover", help="Extract carved files into destination folder")
    p_scan.add_argument("--report", help="Save forensic HTML audit report path")

    # inspect
    p_ins = subparsers.add_parser("inspect", help="Inspect MBR/GPT partition tables and filesystems")
    p_ins.add_argument("target", help="Path to storage device or disk image")

    # hex
    p_hex = subparsers.add_parser("hex", help="Inspect sectors and byte offsets in hexadecimal")
    p_hex.add_argument("target", help="Path to storage target")
    p_hex.add_argument("--offset", default=0, help="Starting byte offset (dec or hex e.g. 0x200)")
    p_hex.add_argument("--length", type=int, default=512, help="Number of bytes to display (default 512)")

    # image
    p_img = subparsers.add_parser("image", help="Create forensic bit-by-bit raw disk clone")
    p_img.add_argument("source", help="Source drive or file")
    p_img.add_argument("dest", help="Destination disk image path (.img / .raw)")

    # demo
    p_demo = subparsers.add_parser("demo", help="Generate simulated test disk image")
    p_demo.add_argument("--output", default="samples/demo_disk.img", help="Output path")
    p_demo.add_argument("--size", type=int, default=16, help="Size in megabytes")

    args = parser.parse_args()

    if args.command == "scan":
        cmd_scan(args)
    elif args.command == "inspect":
        cmd_inspect(args)
    elif args.command == "hex":
        cmd_hex(args)
    elif args.command == "image":
        cmd_image(args)
    elif args.command == "demo":
        cmd_demo(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
