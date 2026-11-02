"""
Unit tests for signature definitions and size calculators.
"""

import unittest
from datarecover.signatures import (
    SIGNATURES,
    calc_png_size,
    calc_bmp_size,
    calc_riff_size,
    calc_sqlite_size,
    calc_zip_size,
    validate_png,
    validate_jpeg,
    validate_pdf,
    validate_sqlite,
    validate_zip,
)
from datarecover.sample_generator import (
    create_minimal_png,
    create_minimal_jpeg,
    create_minimal_pdf,
    create_minimal_sqlite,
    create_minimal_zip,
    create_minimal_wav,
)


class TestSignatures(unittest.TestCase):
    def test_signatures_loaded(self):
        self.assertGreater(len(SIGNATURES), 15)

    def test_png_size_calc_and_validation(self):
        png_data = create_minimal_png()
        size = calc_png_size(png_data, 0)
        self.assertEqual(size, len(png_data))
        self.assertGreater(validate_png(png_data), 0.7)

    def test_jpeg_validation(self):
        jpeg_data = create_minimal_jpeg()
        self.assertGreater(validate_jpeg(jpeg_data), 0.7)

    def test_pdf_validation(self):
        pdf_data = create_minimal_pdf()
        self.assertGreater(validate_pdf(pdf_data), 0.7)

    def test_sqlite_size_calc_and_validation(self):
        sqlite_data = create_minimal_sqlite()
        size = calc_sqlite_size(sqlite_data, 0)
        self.assertEqual(size, len(sqlite_data))
        self.assertEqual(validate_sqlite(sqlite_data), 1.0)

    def test_zip_size_calc_and_validation(self):
        zip_data = create_minimal_zip()
        size = calc_zip_size(zip_data, 0)
        self.assertEqual(size, len(zip_data))
        self.assertGreater(validate_zip(zip_data), 0.7)

    def test_wav_riff_size_calc(self):
        wav_data = create_minimal_wav()
        size = calc_riff_size(wav_data, 0)
        self.assertEqual(size, len(wav_data))


if __name__ == "__main__":
    unittest.main()
