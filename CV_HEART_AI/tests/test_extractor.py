
import unittest

from medical_extractor.medical_extractor import (
    extract_medical_data,
    extract_parameters_from_page,
    detect_report_type,
    detect_report_date,
    detect_patient_name,
    detect_patient_gender,
    validate_unit
)


class TestMedicalExtractor(unittest.TestCase):

    def setUp(self):
        self.sample_ocr = {
            "file_name": "test_report.pdf",
            "total_pages": 1,
            "status": "completed",
            "pages": [
                {
                    "page_number": 1,
                    "text": """
                    COMPLETE BLOOD COUNT
                    Patient Age: 45
                    Hemoglobin: 13.5 g/dL
                    WBC: 7500
                    RBC: 4.8
                    Platelets: 250000

                    KIDNEY FUNCTION
                    Creatinine: 1.0 mg/dL
                    Urea: 30 mg/dL

                    LIVER FUNCTION
                    ALT: 25 U/L
                    AST: 22 U/L

                    THYROID FUNCTION
                    TSH: 2.5 mIU/L
                    """,
                    "confidence": 96.5,
                    "needs_review": False
                }
            ]
        }

    # ==========================================
    # BASIC EXTRACTION TESTS
    # ==========================================

    def test_age_extraction(self):
        result = extract_medical_data(self.sample_ocr)

        self.assertEqual(
            result["patient_information"]["age"],
            45
        )

    def test_hemoglobin_extraction(self):
        result = extract_medical_data(self.sample_ocr)

        parameters = {
            item["parameter_name"]: item
            for item in result["parameters"]
        }

        self.assertEqual(
            parameters["hemoglobin"]["normalized_value"],
            13.5
        )

        self.assertEqual(
            parameters["hemoglobin"]["unit"],
            "g/dl"
        )

    def test_creatinine_extraction(self):
        result = extract_medical_data(self.sample_ocr)

        parameters = {
            item["parameter_name"]: item
            for item in result["parameters"]
        }

        self.assertEqual(
            parameters["creatinine"]["normalized_value"],
            1
        )

    def test_report_type(self):
        result = detect_report_type(
            "CBC Kidney Function Liver Function"
        )

        self.assertEqual(
            result,
            "Multi-panel Medical Report"
        )

    def test_missing_date(self):
        result = detect_report_date(
            "Patient Age: 45"
        )

        self.assertIsNone(result)

    def test_source_page(self):
        result = extract_medical_data(self.sample_ocr)

        self.assertTrue(
            all(
                item["source_page"] == 1
                for item in result["parameters"]
            )
        )

    # ==========================================
    # CBC TESTS
    # ==========================================

    def test_wbc_extraction(self):
        page = {
            "page_number": 1,
            "text": "WBC: 7500 cells/uL",
            "method": "digital_text",
            "confidence": None
        }

        result = extract_parameters_from_page(page)

        self.assertEqual(
            result[0]["parameter_name"],
            "wbc"
        )

        self.assertEqual(
            result[0]["normalized_value"],
            7500
        )

        self.assertEqual(
            result[0]["unit"],
            "cells/ul"
        )

    def test_rbc_extraction(self):
        page = {
            "page_number": 1,
            "text": "RBC: 4.5 million/uL",
            "method": "digital_text",
            "confidence": None
        }

        result = extract_parameters_from_page(page)

        self.assertEqual(
            result[0]["parameter_name"],
            "rbc"
        )

        self.assertEqual(
            result[0]["normalized_value"],
            4.5
        )

        self.assertEqual(
            result[0]["unit"],
            "million/ul"
        )

    def test_platelets_extraction(self):
        page = {
            "page_number": 1,
            "text": "Platelets: 250 10^3/uL",
            "method": "digital_text",
            "confidence": None
        }

        result = extract_parameters_from_page(page)

        self.assertEqual(
            result[0]["parameter_name"],
            "platelets"
        )

        self.assertEqual(
            result[0]["normalized_value"],
            250
        )

        self.assertEqual(
            result[0]["unit"],
            "10^3/ul"
        )

    def test_unit_normalization(self):
        self.assertEqual(
            validate_unit("mg/dL"),
            "mg/dl"
        )

        self.assertEqual(
            validate_unit("g/dL"),
            "g/dl"
        )

        self.assertEqual(
            validate_unit("cells/µL"),
            "cells/ul"
        )

        self.assertEqual(
            validate_unit("cells/μL"),
            "cells/ul"
        )

        self.assertEqual(
            validate_unit("10³/uL"),
            "10^3/ul"
        )

        self.assertEqual(
            validate_unit("K/uL"),
            "k/ul"
        )

        self.assertIsNone(
            validate_unit("unknown_unit")
        )

    # ==========================================
    # DIABETES TESTS
    # ==========================================

    def test_glucose_extraction(self):
        page = {
            "page_number": 1,
            "text": "Blood Glucose: 110 mg/dL",
            "method": "digital_text",
            "confidence": None
        }

        result = extract_parameters_from_page(page)

        glucose = next(
            item for item in result
            if item["parameter_name"] == "glucose"
        )

        self.assertEqual(
            glucose["normalized_value"],
            110
        )

        self.assertEqual(
            glucose["unit"],
            "mg/dl"
        )

    def test_hba1c_extraction(self):
        page = {
            "page_number": 1,
            "text": "HbA1c: 6.5%",
            "method": "digital_text",
            "confidence": None
        }

        result = extract_parameters_from_page(page)

        hba1c = next(
            item for item in result
            if item["parameter_name"] == "hba1c"
        )

        self.assertEqual(
            hba1c["normalized_value"],
            6.5
        )

        self.assertEqual(
            hba1c["unit"],
            "%"
        )

    # ==========================================
    # LIPID PROFILE TESTS
    # ==========================================

    def test_total_cholesterol_extraction(self):
        page = {
            "page_number": 1,
            "text": "Total Cholesterol: 180 mg/dL",
            "method": "digital_text",
            "confidence": None
        }

        result = extract_parameters_from_page(page)

        item = next(
            x for x in result
            if x["parameter_name"] == "total_cholesterol"
        )

        self.assertEqual(
            item["normalized_value"],
            180
        )

        self.assertEqual(
            item["unit"],
            "mg/dl"
        )

    def test_hdl_extraction(self):
        page = {
            "page_number": 1,
            "text": "HDL: 45 mg/dL",
            "method": "digital_text",
            "confidence": None
        }

        result = extract_parameters_from_page(page)

        item = next(
            x for x in result
            if x["parameter_name"] == "hdl"
        )

        self.assertEqual(
            item["normalized_value"],
            45
        )

        self.assertEqual(
            item["unit"],
            "mg/dl"
        )

    def test_ldl_extraction(self):
        page = {
            "page_number": 1,
            "text": "LDL: 110 mg/dL",
            "method": "digital_text",
            "confidence": None
        }

        result = extract_parameters_from_page(page)

        item = next(
            x for x in result
            if x["parameter_name"] == "ldl"
        )

        self.assertEqual(
            item["normalized_value"],
            110
        )

        self.assertEqual(
            item["unit"],
            "mg/dl"
        )

    def test_triglycerides_extraction(self):
        page = {
            "page_number": 1,
            "text": "Triglycerides: 150 mg/dL",
            "method": "digital_text",
            "confidence": None
        }

        result = extract_parameters_from_page(page)

        item = next(
            x for x in result
            if x["parameter_name"] == "triglycerides"
        )

        self.assertEqual(
            item["normalized_value"],
            150
        )

        self.assertEqual(
            item["unit"],
            "mg/dl"
        )

    # ==========================================
    # KIDNEY FUNCTION TESTS
    # ==========================================

    def test_urea_extraction(self):
        page = {
            "page_number": 1,
            "text": "Urea: 30 mg/dL",
            "method": "digital_text",
            "confidence": None
        }

        result = extract_parameters_from_page(page)

        item = next(
            x for x in result
            if x["parameter_name"] == "urea"
        )

        self.assertEqual(
            item["normalized_value"],
            30
        )

        self.assertEqual(
            item["unit"],
            "mg/dl"
        )

    def test_creatinine_unit_extraction(self):
        page = {
            "page_number": 1,
            "text": "Creatinine: 1.0 mg/dL",
            "method": "digital_text",
            "confidence": None
        }

        result = extract_parameters_from_page(page)

        item = next(
            x for x in result
            if x["parameter_name"] == "creatinine"
        )

        self.assertEqual(
            item["normalized_value"],
            1
        )

        self.assertEqual(
            item["unit"],
            "mg/dl"
        )

    # ==========================================
    # LIVER FUNCTION TESTS
    # ==========================================

    def test_alt_extraction(self):
        page = {
            "page_number": 1,
            "text": "ALT: 25 U/L",
            "method": "digital_text",
            "confidence": None
        }

        result = extract_parameters_from_page(page)

        item = next(
            x for x in result
            if x["parameter_name"] == "alt"
        )

        self.assertEqual(
            item["normalized_value"],
            25
        )

        self.assertEqual(
            item["unit"],
            "u/l"
        )

    def test_ast_extraction(self):
        page = {
            "page_number": 1,
            "text": "AST: 22 U/L",
            "method": "digital_text",
            "confidence": None
        }

        result = extract_parameters_from_page(page)

        item = next(
            x for x in result
            if x["parameter_name"] == "ast"
        )

        self.assertEqual(
            item["normalized_value"],
            22
        )

        self.assertEqual(
            item["unit"],
            "u/l"
        )

    # ==========================================
    # THYROID TESTS
    # ==========================================

    def test_tsh_extraction(self):
        page = {
            "page_number": 1,
            "text": "TSH: 2.5 mIU/L",
            "method": "digital_text",
            "confidence": None
        }

        result = extract_parameters_from_page(page)

        item = next(
            x for x in result
            if x["parameter_name"] == "tsh"
        )

        self.assertEqual(
            item["normalized_value"],
            2.5
        )

        self.assertEqual(
            item["unit"],
            "miu/l"
        )

    # ==========================================
    # CARDIAC TESTS
    # ==========================================

    def test_systolic_bp_extraction(self):
        page = {
            "page_number": 1,
            "text": "Blood Pressure: 120/80 mmHg",
            "method": "digital_text",
            "confidence": None
        }

        result = extract_parameters_from_page(page)

        item = next(
            x for x in result
            if x["parameter_name"] == "systolic_bp"
        )

        self.assertEqual(item["normalized_value"], 120)
        self.assertEqual(item["unit"], "mmhg")

    def test_diastolic_bp_extraction(self):
        page = {
            "page_number": 1,
            "text": "Blood Pressure: 120/80 mmHg",
            "method": "digital_text",
            "confidence": None
        }

        result = extract_parameters_from_page(page)

        item = next(
            x for x in result
            if x["parameter_name"] == "diastolic_bp"
        )

        self.assertEqual(item["normalized_value"], 80)
        self.assertEqual(item["unit"], "mmhg")

    def test_heart_rate_extraction(self):
        page = {
            "page_number": 1,
            "text": "Heart Rate: 75 bpm",
            "method": "digital_text",
            "confidence": None
        }

        result = extract_parameters_from_page(page)

        item = next(
            x for x in result
            if x["parameter_name"] == "heart_rate"
        )

        self.assertEqual(item["normalized_value"], 75)
        self.assertEqual(item["unit"], "bpm")

    # ==========================================
    # PATIENT INFORMATION TESTS
    # ==========================================

    def test_patient_name_extraction(self):
        text = "Patient Name: Rahul Sharma\nAge: 45"

        result = detect_patient_name(text)

        self.assertEqual(result, "Rahul Sharma")

    def test_patient_gender_extraction(self):
        text = "Gender: Male"

        result = detect_patient_gender(text)

        self.assertEqual(result, "Male")

    def test_report_date_extraction(self):
        text = "Report Date: 25/12/2026"

        result = detect_report_date(text)

        self.assertEqual(result, "2026-12-25")


if __name__ == "__main__":
    unittest.main(verbosity=2)
