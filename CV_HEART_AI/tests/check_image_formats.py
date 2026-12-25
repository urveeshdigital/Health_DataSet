
import json
import sys
from pathlib import Path

# Add project root to Python import path
PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

from ocr_engine.ocr_engine import extract_text_from_report

files = [
    PROJECT_DIR / "sample_reports" / "image_test.png",
    PROJECT_DIR / "sample_reports" / "image_test.jpg",
    PROJECT_DIR / "sample_reports" / "image_test.jpeg"
]

results = []

for file_path in files:
    try:
        result = extract_text_from_report(str(file_path))
        page = result["pages"][0]

        results.append({
            "file": file_path.name,
            "status": result["status"],
            "confidence": page["confidence"],
            "needs_review": page["needs_review"],
            "text_length": len(page["text"]),
            "text_preview": page["text"][:100]
        })

    except Exception as error:
        results.append({
            "file": file_path.name,
            "error": str(error)
        })

print(json.dumps(results, indent=4, ensure_ascii=False))
