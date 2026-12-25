import sys
import json
from pathlib import Path

from PIL import Image
import pytesseract
from pytesseract import Output

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

from ocr_engine.ocr_engine import preprocess_image, OCR_LANGUAGE
from ocr_engine.table_extractor import extract_table_from_words

image = Image.open(
    PROJECT_DIR / "sample_reports" / "medical_table_test.png"
)

processed = preprocess_image(image)

data = pytesseract.image_to_data(
    processed,
    lang=OCR_LANGUAGE,
    config="--oem 3 --psm 11",
    output_type=Output.DICT
)

words = []

for i, text in enumerate(data["text"]):
    text = text.strip()

    try:
        confidence = float(data["conf"][i])
    except (ValueError, TypeError):
        continue

    if not text or confidence < 0:
        continue

    words.append({
        "text": text,
        "confidence": confidence,
        "position": {
            "left": data["left"][i],
            "top": data["top"][i],
            "width": data["width"][i],
            "height": data["height"][i]
        }
    })

tables = extract_table_from_words(
    words,
    page_number=1
)

print(json.dumps(tables, indent=4))

if tables:
    print("\nTABLE EXTRACTION SUCCESSFUL!")
    print("Rows detected:", len(tables[0]["rows"]))
else:
    print("\nTABLE NOT DETECTED - REVIEW REQUIRED")
