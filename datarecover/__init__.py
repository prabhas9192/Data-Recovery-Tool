"""
Data Recovery Tool - Forensic Carving, Sector Inspection & Disk Imaging Engine.
"""

__version__ = "1.0.0"
__author__ = "Antigravity Pair Programmer"

from .signatures import SIGNATURES, FileSignature, get_signatures_by_category
from .carver import CarverScanner, CarvedFile
from .devices import get_all_storage_targets, get_block_devices, find_disk_images
from .partitions import inspect_storage_target, parse_mbr, parse_gpt, detect_filesystem
from .hexviewer import read_sector_view, search_pattern_in_target
from .imager import DiskImager
from .reporter import generate_html_report, generate_json_report, generate_csv_report
