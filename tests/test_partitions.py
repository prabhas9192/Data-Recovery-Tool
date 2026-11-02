"""
Unit tests for partition table analysis and filesystem detection.
"""

import os
import unittest
import tempfile
from datarecover.partitions import parse_mbr, inspect_storage_target
from datarecover.sample_generator import create_sample_disk_image


class TestPartitions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.mkdtemp()
        cls.image_path = os.path.join(cls.temp_dir, "test_part.img")
        create_sample_disk_image(cls.image_path, size_mb=2)

    def test_inspect_mbr(self):
        info = inspect_storage_target(self.image_path)
        self.assertTrue(info["readable"])
        mbr = info["mbr"]
        self.assertIsNotNone(mbr)
        self.assertTrue(mbr["valid_signature"])
        self.assertEqual(mbr["partition_count"], 1)

        part = mbr["partitions"][0]
        self.assertTrue(part["bootable"])
        self.assertEqual(part["type_code"], "0x83")
        self.assertEqual(part["start_lba"], 2048)


if __name__ == "__main__":
    unittest.main()
