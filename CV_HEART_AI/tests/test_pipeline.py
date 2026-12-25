
import unittest
from pathlib import Path

from ocr_engine.ocr_engine import extract_text_from_report
from medical_extractor.medical_extractor import extract_medical_data


# Project paths
PROJECT_DIR = Path(__file__).resolve().parents[1]
REPORT_DIR = PROJECT_DIR / "sample_reports"


def process_medical_report(file_path: str) -> dict:
    """
    Complete CV-HEART processing pipeline:
    PDF/Image -> OCR -> Medical Extraction -> Reference Range -> Summary
    """

    file_path = Path(file_path)

    if not file_path.is_absolute():
        file_path = PROJECT_DIR / file_path

    if not file_path.exists():
        raise FileNotFoundError(f"Report not found: {file_path}")

    ocr_result = extract_text_from_report(str(file_path))
    medical_result = extract_medical_data(ocr_result)

    return {
        "ocr_output": ocr_result,
        "medical_data": medical_result
    }


def get_parameter_map(medical_data):
    return {
        item["parameter_name"]: item
        for item in medical_data["parameters"]
    }


class TestMedicalPipeline(unittest.TestCase):

    def test_digital_pdf_pipeline(self):
        result = process_medical_report(
            REPORT_DIR / "sample.pdf"
        )

        ocr = result["ocr_output"]
        data = result["medical_data"]

        self.assertEqual(ocr["status"], "completed")
        self.assertEqual(
            ocr["pages"][0]["method"],
            "digital_text"
        )

        self.assertEqual(
            data["patient_information"]["age"],
            45
        )

        parameters = get_parameter_map(data)

        expected = {
            "systolic_bp",
            "diastolic_bp",
            "heart_rate",
            "total_cholesterol"
        }

        self.assertTrue(expected.issubset(parameters.keys()))
        self.assertEqual(data["summary"]["total_parameters"], 4)

    def test_scanned_pdf_pipeline(self):
        result = process_medical_report(
            REPORT_DIR / "scanned_test.pdf"
        )

        ocr = result["ocr_output"]
        data = result["medical_data"]

        self.assertEqual(ocr["status"], "completed")
        self.assertEqual(
            ocr["pages"][0]["method"],
            "ocr"
        )

        self.assertEqual(
            data["patient_information"]["age"],
            52
        )

        self.assertEqual(
            data["summary"]["total_parameters"],
            8
        )

        for parameter in data["parameters"]:
            self.assertIsNotNone(
                parameter["extraction_confidence"]
            )

    def test_reference_range_pipeline(self):
        result = process_medical_report(
            REPORT_DIR / "reference_range_test.pdf"
        )

        data = result["medical_data"]
        parameters = get_parameter_map(data)

        self.assertEqual(
            parameters["hemoglobin"]["abnormality_indicator"],
            "NORMAL"
        )

        self.assertEqual(
            parameters["total_cholesterol"]["abnormality_indicator"],
            "NORMAL"
        )

    def test_abnormality_detection_pipeline(self):
        result = process_medical_report(
            REPORT_DIR / "abnormality_test.pdf"
        )

        data = result["medical_data"]
        parameters = get_parameter_map(data)

        self.assertEqual(
            parameters["hemoglobin"]["abnormality_indicator"],
            "LOW"
        )

        self.assertEqual(
            parameters["total_cholesterol"]["abnormality_indicator"],
            "HIGH"
        )

        self.assertEqual(
            parameters["glucose"]["abnormality_indicator"],
            "UNKNOWN"
        )

        summary = data["summary"]

        self.assertEqual(summary["low_count"], 1)
        self.assertEqual(summary["high_count"], 1)
        self.assertEqual(summary["unknown_count"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
