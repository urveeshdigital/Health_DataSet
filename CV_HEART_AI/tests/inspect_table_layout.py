import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

import pytesseract
from pytesseract import Output
from PIL import Image

import ocr_engine.ocr_engine as engine

image_path = PROJECT_DIR / "sample_reports" / "medical_table_test.png"

image = Image.open(image_path)

processed = engine.preprocess_image(image)

data = pytesseract.image_to_data(
    processed,
    lang=engine.OCR_LANGUAGE,
    config="--oem 3 --psm 11",
    output_type=Output.DICT
)

print("\n========== TABLE WORD POSITIONS ==========")

for i, word in enumerate(data["text"]):

    word = word.strip()

    if not word:
        continue

    print(
        f"Text: {word:18} "
        f"X: {data['left'][i]:4} "
        f"Y: {data['top'][i]:4} "
        f"Confidence: {data['conf'][i]}"
    )
