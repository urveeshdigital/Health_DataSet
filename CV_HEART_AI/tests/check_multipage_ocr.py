from pathlib import Path
import sys
import json

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

from ocr_engine.ocr_engine import extract_text_from_report

file_path = PROJECT_DIR / "sample_reports/multipage_ocr_test.pdf"

result = extract_text_from_report(str(file_path))

print(json.dumps({
    "total_pages": result["total_pages"],
    "status": result["status"],
    "pages": [
        {
            "page_number": page["page_number"],
            "method": page["method"],
            "confidence": page["confidence"],
            "needs_review": page["needs_review"],
            "text_preview": page["text"][:100]
        }
        for page in result["pages"]
    ]
}, indent=4))

assert result["total_pages"] == 2
assert result["pages"][0]["method"] == "digital_text"
assert result["pages"][1]["method"] == "ocr"

print("\nMULTI-PAGE OCR TEST PASSED!")
