
import json

from medical_extractor.medical_extractor import extract_medical_data


sample_ocr = {
    "file_name": "synthetic_medical_report.pdf",
    "file_type": ".pdf",
    "total_pages": 1,
    "status": "completed",
    "pages": [
        {
            "page_number": 1,
            "text": """
            COMPLETE BLOOD COUNT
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

            THYROID PROFILE
            TSH: 2.5
            """,
            "confidence": 96.5,
            "method": "ocr",
            "needs_review": False
        }
    ]
}

result = extract_medical_data(sample_ocr)

print(json.dumps(result, indent=4))

with open(
    "sample_reports/medical_test_output.json",
    "w",
    encoding="utf-8"
) as file:
    json.dump(result, file, indent=4)

print("\nMedical extraction test completed!")
