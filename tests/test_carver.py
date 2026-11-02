"""
Unit tests for CarverScanner file carving and extraction.
"""

import os
import unittest
import tempfile
import sqlite3
import zipfile
from datarecover.carver import CarverScanner
from datarecover.sample_generator import create_sample_disk_image


class TestCarver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.mkdtemp()
        cls.image_path = os.path.join(cls.temp_dir, "test_disk.img")
        create_sample_disk_image(cls.image_path, size_mb=4)

    def test_carver_quick_scan(self):
        scanner = CarverScanner(self.image_path, mode="quick")
        scanner.start()
        scanner._worker_thread.join(timeout=10)

        self.assertEqual(scanner.state, "completed")
        self.assertGreaterEqual(len(scanner.found_files), 6)

        # Check types found
        exts = {f.extension for f in scanner.found_files}
        self.assertIn("jpg", exts)
        self.assertIn("png", exts)
        self.assertIn("pdf", exts)
        self.assertIn("db", exts)
        self.assertIn("zip", exts)
        self.assertIn("wav", exts)

    def test_file_extraction_and_integrity(self):
        scanner = CarverScanner(self.image_path, mode="quick")
        scanner.start()
        scanner._worker_thread.join(timeout=10)

        extract_dir = os.path.join(self.temp_dir, "extracted")
        recovered = scanner.extract_all(extract_dir)
        self.assertGreaterEqual(len(recovered), 6)

        # Verify extracted database opens cleanly
        db_file = next(f for f in recovered if f.extension == "db")
        conn = sqlite3.connect(db_file.extracted_path)
        rows = conn.execute("SELECT * FROM evidence").fetchall()
        conn.close()
        self.assertEqual(len(rows), 2)

        # Verify extracted zip archive unzips cleanly
        zip_file = next(f for f in recovered if f.extension == "zip")
        with zipfile.ZipFile(zip_file.extracted_path) as z:
            names = z.namelist()
            self.assertIn("evidence_log.txt", names)


if __name__ == "__main__":
    unittest.main()
