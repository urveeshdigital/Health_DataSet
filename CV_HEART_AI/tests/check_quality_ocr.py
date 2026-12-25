import sys
import json
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

from ocr_engine.ocr_engine import extract_text_from_report


files = [
    "blurred_test.png",
    "noisy_test.png"
]

results = []

for filename in files:

    file_path = PROJECT_DIR / "sample_reports" / filename

    try:
        result = extract_text_from_report(str(file_path))
        page = result["pages"][0]

        results.append({
            "file": filename,
            "status": result["status"],
            "confidence": page["confidence"],
            "needs_review": page["needs_review"],
            "text_length": len(page["text"]),
            "text_preview": page["text"][:150]
        })

    except Exception as error:
        results.append({
            "file": filename,
            "error": str(error)
        })

print(json.dumps(results, indent=4, ensure_ascii=False))