import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

from ocr_engine.ocr_engine import extract_text_from_report

# Test 1: Missing file
try:
    extract_text_from_report(
        str(PROJECT_DIR / "sample_reports" / "missing.pdf")
    )
except FileNotFoundError as error:
    print("MISSING FILE: PASS")
    print(error)

# Test 2: Unsupported format
unsupported_file = PROJECT_DIR / "sample_reports" / "unsupported.txt"
unsupported_file.write_text("Test document", encoding="utf-8")

try:
    extract_text_from_report(str(unsupported_file))
except ValueError as error:
    print("UNSUPPORTED FORMAT: PASS")
    print(error)

# Test 3: Corrupt PDF
corrupt_file = PROJECT_DIR / "sample_reports" / "corrupt.pdf"
corrupt_file.write_bytes(b"This is not a valid PDF")

try:
    extract_text_from_report(str(corrupt_file))
except Exception as error:
    print("CORRUPT PDF: ERROR HANDLED")
    print(type(error).__name__, error)
