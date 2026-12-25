import sys
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

import pymupdf
from PIL import Image

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

from ocr_engine.ocr_engine import (
    extract_text_from_report,
    deskew_image,
    correct_image_orientation
)


class TestOCRImageFormats(unittest.TestCase):

    # ==========================================
    # IMAGE FORMAT HELPER
    # ==========================================

    def check_image_format(self, filename, extension):

        file_path = PROJECT_DIR / "sample_reports" / filename

        self.assertTrue(
            file_path.exists(),
            f"File not found: {file_path}"
        )

        result = extract_text_from_report(str(file_path))

        self.assertEqual(result["file_type"], extension)
        self.assertEqual(result["total_pages"], 1)

        page = result["pages"][0]

        self.assertEqual(page["page_number"], 1)
        self.assertEqual(page["method"], "ocr")
        self.assertTrue(page["text"])

        self.assertIn(
            result["status"],
            ["completed", "completed_with_warnings"]
        )

        if (
            page["confidence"] is not None
            and page["confidence"] < 85
        ):
            self.assertTrue(page["needs_review"])

        return result

    # ==========================================
    # 1. PNG TEST
    # ==========================================

    def test_png_ocr(self):
        self.check_image_format(
            "image_test.png",
            ".png"
        )

    # ==========================================
    # 2. JPG TEST
    # ==========================================

    def test_jpg_ocr(self):
        self.check_image_format(
            "image_test.jpg",
            ".jpg"
        )

    # ==========================================
    # 3. JPEG TEST
    # ==========================================

    def test_jpeg_ocr(self):
        self.check_image_format(
            "image_test.jpeg",
            ".jpeg"
        )

    # ==========================================
    # 4. MULTI-PAGE PDF TEST
    # ==========================================

    def test_multipage_mixed_pdf(self):

        file_path = (
            PROJECT_DIR
            / "sample_reports"
            / "multipage_ocr_test.pdf"
        )

        self.assertTrue(file_path.exists())

        result = extract_text_from_report(str(file_path))

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["total_pages"], 2)

        self.assertEqual(
            result["pages"][0]["method"],
            "digital_text"
        )

        self.assertEqual(
            result["pages"][1]["method"],
            "ocr"
        )

        self.assertEqual(
            result["pages"][0]["page_number"], 1
        )

        self.assertEqual(
            result["pages"][1]["page_number"], 2
        )

    # ==========================================
    # 5. DESKEW TEST
    # ==========================================

    def test_deskew_image(self):

        image_path = (
            PROJECT_DIR
            / "sample_reports"
            / "deskew_test.png"
        )

        self.assertTrue(image_path.exists())

        image = Image.open(image_path)

        corrected, info = deskew_image(image)

        self.assertEqual(
            info["status"],
            "corrected"
        )

        self.assertAlmostEqual(
            info["estimated_skew_degrees"],
            4.86,
            delta=1.0
        )

        self.assertFalse(info["needs_review"])
        self.assertIsNotNone(corrected)

    # ==========================================
    # 6. BLURRED IMAGE TEST
    # ==========================================

    def test_blurred_image_requires_review(self):

        file_path = (
            PROJECT_DIR
            / "sample_reports"
            / "blurred_test.png"
        )

        self.assertTrue(file_path.exists())

        result = extract_text_from_report(str(file_path))
        page = result["pages"][0]

        self.assertTrue(page["needs_review"])
        self.assertIsNotNone(page["confidence"])

        self.assertLess(
            page["confidence"],
            85
        )

        self.assertEqual(
            result["status"],
            "completed_with_warnings"
        )

    # ==========================================
    # 7. NOISY IMAGE TEST
    # ==========================================

    def test_noisy_image_requires_review(self):

        file_path = (
            PROJECT_DIR
            / "sample_reports"
            / "noisy_test.png"
        )

        self.assertTrue(file_path.exists())

        result = extract_text_from_report(str(file_path))
        page = result["pages"][0]

        self.assertTrue(page["needs_review"])
        self.assertIsNotNone(page["confidence"])

        self.assertLess(
            page["confidence"],
            85
        )

        self.assertEqual(
            result["status"],
            "completed_with_warnings"
        )

    # ==========================================
    # 8. MISSING FILE ERROR TEST
    # ==========================================

    def test_missing_file_error(self):

        file_path = (
            PROJECT_DIR
            / "sample_reports"
            / "missing_test.pdf"
        )

        with self.assertRaises(FileNotFoundError):
            extract_text_from_report(str(file_path))

    # ==========================================
    # 9. UNSUPPORTED FORMAT ERROR TEST
    # ==========================================

    def test_unsupported_format_error(self):

        with tempfile.TemporaryDirectory() as temp_dir:

            file_path = Path(temp_dir) / "report.txt"

            file_path.write_text(
                "Invalid medical report",
                encoding="utf-8"
            )

            with self.assertRaises(ValueError):
                extract_text_from_report(str(file_path))

    # ==========================================
    # 10. CORRUPT PDF ERROR TEST
    # ==========================================

    def test_corrupt_pdf_error(self):

        with tempfile.TemporaryDirectory() as temp_dir:

            file_path = Path(temp_dir) / "corrupt.pdf"

            file_path.write_bytes(
                b"This is not a valid PDF"
            )

            with self.assertRaises(pymupdf.FileDataError):
                extract_text_from_report(str(file_path))

    # ==========================================
    # 11. MEDICAL TABLE IMAGE TEST
    # ==========================================

    def test_medical_table_extraction(self):

        file_path = (
            PROJECT_DIR
            / "sample_reports"
            / "medical_table_test.png"
        )

        self.assertTrue(file_path.exists())

        result = extract_text_from_report(str(file_path))

        page = result["pages"][0]
        tables = page["tables"]

        self.assertEqual(len(tables), 1)

        table = tables[0]

        self.assertEqual(
            table["table_type"],
            "medical_lab_results"
        )

        self.assertEqual(len(table["rows"]), 6)

        expected_parameters = {
            "Hemoglobin",
            "WBC",
            "RBC",
            "Platelets",
            "Glucose",
            "Creatinine"
        }

        actual_parameters = {
            row["test_name"]
            for row in table["rows"]
        }

        self.assertEqual(
            actual_parameters,
            expected_parameters
        )

        hemoglobin = next(
            row for row in table["rows"]
            if row["test_name"] == "Hemoglobin"
        )

        rbc = next(
            row for row in table["rows"]
            if row["test_name"] == "RBC"
        )

        self.assertTrue(
            hemoglobin["manual_review_required"]
        )

        self.assertTrue(
            rbc["manual_review_required"]
        )

    # ==========================================
    # 12. MEDICAL TABLE PDF TEST
    # ==========================================

    def test_medical_table_pdf_extraction(self):

        file_path = (
            PROJECT_DIR
            / "sample_reports"
            / "medical_table_test.pdf"
        )

        self.assertTrue(file_path.exists())

        result = extract_text_from_report(str(file_path))

        self.assertEqual(result["total_pages"], 1)

        page = result["pages"][0]

        self.assertEqual(page["method"], "ocr")
        self.assertEqual(len(page["tables"]), 1)

        table = page["tables"][0]

        self.assertEqual(
            table["table_type"],
            "medical_lab_results"
        )

        self.assertEqual(len(table["rows"]), 6)

        rbc = next(
            row for row in table["rows"]
            if row["test_name"] == "RBC"
        )

        self.assertEqual(rbc["result"], "48")
        self.assertTrue(rbc["manual_review_required"])

    # ==========================================
    # 13. HIGH CONFIDENCE ROTATION TEST
    # ==========================================

    def test_high_confidence_rotation_correction(self):

        image = Image.new(
            "RGB",
            (100, 200),
            "white"
        )

        osd_result = {
            "orientation": 270,
            "rotate": 90,
            "orientation_conf": 20.0
        }

        with patch(
            "ocr_engine.ocr_engine.pytesseract.image_to_osd",
            return_value=osd_result
        ):

            corrected, info = correct_image_orientation(image)

        self.assertEqual(
            info["status"],
            "corrected"
        )

        self.assertEqual(
            info["rotation_applied_degrees"],
            90
        )

        self.assertFalse(info["needs_review"])

        self.assertEqual(
            corrected.size,
            (200, 100)
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)