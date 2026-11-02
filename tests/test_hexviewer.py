"""
Unit tests for hex viewer and raw disk imager.
"""

import os
import unittest
import tempfile
from datarecover.hexviewer import read_sector_view, search_pattern_in_target
from datarecover.imager import DiskImager
from datarecover.sample_generator import create_sample_disk_image


class TestHexAndImager(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.mkdtemp()
        cls.image_path = os.path.join(cls.temp_dir, "test_hex.img")
        create_sample_disk_image(cls.image_path, size_mb=2)

    def test_hex_viewer_read_sector(self):
        res = read_sector_view(self.image_path, offset=0, length=64)
        self.assertFalse(res.get("error"))
        self.assertEqual(len(res["rows"]), 4)  # 64 / 16 = 4 rows
        self.assertEqual(res["rows"][0]["offset_hex"], "00000000")

    def test_hex_pattern_search(self):
        # Search for JPEG header FF D8 FF
        res = search_pattern_in_target(self.image_path, pattern="FF D8 FF", is_hex=True)
        self.assertFalse(res.get("error"))
        self.assertGreaterEqual(res["match_count"], 1)

    def test_disk_imager_clone(self):
        clone_path = os.path.join(self.temp_dir, "clone.img")
        imager = DiskImager(self.image_path, clone_path)
        imager.start()
        imager._thread.join(timeout=10)

        st = imager.get_status()
        self.assertEqual(st["state"], "completed")
        self.assertEqual(st["bytes_written"], os.path.getsize(self.image_path))
        self.assertTrue(len(st["sha256"]) == 64)
        self.assertTrue(os.path.exists(clone_path))


if __name__ == "__main__":
    unittest.main()
