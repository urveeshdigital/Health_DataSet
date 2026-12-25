import sys
from pathlib import Path
from PIL import Image
import pytesseract

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

from ocr_engine.ocr_engine import (
    correct_image_orientation,
    deskew_image,
    preprocess_image,
    extract_text_from_report,
    OCR_LANGUAGE
)

image_path = PROJECT_DIR / "sample_reports" / "medical_table_test.png"

image = Image.open(image_path).convert("RGB")

oriented, orientation_info = correct_image_orientation(image)
deskewed, deskew_info = deskew_image(oriented)
processed = preprocess_image(deskewed)

print("\nORIENTATION:")
print(orientation_info)

print("\nDESKEW:")
print(deskew_info)

print("\nIMAGE SIZE:")
print(processed.size)

for psm in [3, 4, 6, 11]:

    print(f"\n========== PSM {psm} ==========")

    text = pytesseract.image_to_string(
        processed,
        lang=OCR_LANGUAGE,
        config=f"--oem 3 --psm {psm}"
    )

    print(text)

print("\n========== CURRENT ENGINE OUTPUT ==========")

result = extract_text_from_report(str(image_path))
page = result["pages"][0]

print("Status:", result["status"])
print("Confidence:", page["confidence"])
print("Word count:", len(page["word_confidence"]))
print("Text:", page["text"])
