# Data Recovery Tool - Forensic Carving & Disk Imaging Suite

A high-performance, modular data recovery and forensic analysis suite built with Python, zero-dependency REST services, and a modern `shadcn/ui`-inspired interface.

Designed to carve deleted and corrupted files from raw storage block devices, partition volumes, and disk images (`.raw`, `.img`, `.dd`).

---

## Key Features

- **Advanced Signature Carving Engine**:
  - Sliding-window byte stream scanning with chunk overlap buffers to prevent edge misses.
  - Sector-aligned **Quick Scan** (512-byte boundaries) and unaligned **Deep Scan** (byte-by-byte).
  - Dynamic size calculators and EOF footer parsers for exact container bounding.
  - Cryptographic integrity scoring and validation (0 to 100%).
  - Supported file formats:
    - **Images**: JPEG (JFIF/Exif), PNG (IHDR/IEND chunk validation), GIF87a/89a, BMP, WEBP.
    - **Documents**: PDF (%PDF- to %%EOF with object validation).
    - **Archives**: ZIP, DOCX, XLSX, PPTX, 7-Zip, GZIP, RAR.
    - **Databases**: SQLite 3 (exact page calculation from header).
    - **Media**: MP4/MOV (atom box parser), WAV, MP3 (ID3v2), FLAC, MKV/WebM, AVI.
    - **Executables**: ELF binaries, Windows PE / EXE / DLL.

- **Storage Target & Block Device Discovery**:
  - Automatic detection of physical storage drives and partitions via `lsblk` and `/sys/block`.
  - Scans user directories for raw disk images (`.img`, `.raw`, `.dd`, `.iso`, `.vmdk`).
  - Read access validation and custom target path support.

- **Sector Hex & Low-Level Byte Inspector**:
  - Interactive sector-by-sector hexadecimal dump with ASCII interpretation.
  - Fast jump to arbitrary byte offset (decimal or hex `0x...`) or LBA sector.
  - High-speed pattern search across disk sectors (supporting string text and hex byte sequences).

- **Partition & Superblock Analysis**:
  - **MBR (Master Boot Record)**: Decodes partition entries, bootable active flags, partition types, and start LBA sectors.
  - **GPT (GUID Partition Table)**: Decodes EFI PART header, partition GUIDs, and partition names.
  - **Filesystem Superblock Detection**: FAT12/16/32, NTFS ($MFT cluster), Ext2/3/4 (inodes/blocks), and exFAT.

- **Bit-by-Bit Forensic Disk Imager (Cloning)**:
  - Byte-for-byte drive cloning to raw forensic images.
  - Automatic bad-sector tolerance (zero-fills unreadable sectors without halting).
  - Live SHA-256 and MD5 cryptographic checksum generation.

- **Forensic Audit Reports**:
  - Generates verifiable chain-of-custody recovery manifests in HTML, CSV, and JSON formats.

- **User Interface**:
  - Modern `shadcn/ui` zinc theme (Dark Mode / Light Mode).
  - Clean vector SVG icons (zero unicode emojis).
  - Native Desktop GUI via PySide6 / QtWebEngine.
  - Headless Web Server mode for remote or server use.
  - Command-Line Interface (CLI) for scripting and automation.

---

## Getting Started

### 1. Launching the Desktop Application
```bash
python3 run.py
```

### 2. Launching Web Server Mode (Headless)
```bash
python3 run.py --web --port 8080 --open-browser
```
Access the dashboard at `http://127.0.0.1:8080`.

### 3. Command-Line Interface (CLI)

#### Create a Simulated Test Disk Image
```bash
python3 run.py --cli demo --output samples/demo_disk.img --size 16
```

#### Inspect Partitions and Filesystems
```bash
python3 run.py --cli inspect samples/demo_disk.img
```

#### Inspect Hex Sectors
```bash
python3 run.py --cli hex samples/demo_disk.img --offset 0xc800 --length 128
```

#### Scan and Recover Carved Files
```bash
python3 run.py --cli scan samples/demo_disk.img --quick --recover ./recovered_files/ --report report.html
```

#### Clone a Drive (Forensic Disk Imaging)
```bash
python3 run.py --cli image /dev/sdb ./backup.img
```

---

## Running Automated Tests

Run the full test suite covering carver validation, partition parsers, hex viewer, and disk imager:
```bash
python3 -m unittest discover -s tests -v
```

---

## Architecture

```
Data-Recovery-Tool/
├── datarecover/
│   ├── __init__.py
│   ├── cli.py               # CLI subcommands (scan, inspect, hex, image, demo)
│   ├── signatures.py        # Magic byte definitions, size calculators, validators
│   ├── carver.py            # Streaming carver engine with chunk buffers and overlap
│   ├── devices.py           # Block device discovery & image scanner
│   ├── partitions.py        # MBR / GPT table & filesystem superblock parsers
│   ├── imager.py            # Bit-by-bit disk imaging with bad-sector handling
│   ├── hexviewer.py         # 16-byte sector hex inspector and byte pattern search
│   ├── reporter.py          # Forensic audit report generator (HTML, CSV, JSON)
│   ├── sample_generator.py  # Synthetic test disk image creator
│   └── web/
│       ├── server.py        # Multithreaded REST API server
│       └── static/          # Modern shadcn/ui frontend (HTML, CSS, JS)
├── desktop.py               # PySide6 desktop launcher
├── run.py                   # Universal CLI/Web/GUI entrypoint
├── tests/                   # 13 comprehensive test cases
├── samples/                 # Sample disk image storage
└── Prototype/               # Preserved original prototypes
```

---

## License

MIT License. Designed and developed with care.
