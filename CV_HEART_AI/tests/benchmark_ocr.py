import sys
import json
import re
import time
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

from ocr_engine.ocr_engine import extract_text_from_report


# ==========================================
# 1. REFERENCE TEXT
# ==========================================

REFERENCE_TEXT = """
MEDICAL LABORATORY REPORT
Patient Name: Rahul Sharma
Patient Age: 45 Years
Gender: Male
Report Date: 25-12-2026
COMPLETE BLOOD COUNT
Hemoglobin: 13.5 g/dL
WBC: 7500 cells/uL
RBC: 4.8 million/uL
Platelets: 250000 cells/uL
DIABETES PROFILE
Blood Glucose: 110 mg/dL
HbA1c: 5.8 percent
LIPID PROFILE
Total Cholesterol: 180 mg/dL
HDL Cholesterol: 45 mg/dL
LDL Cholesterol: 100 mg/dL
Triglycerides: 150 mg/dL
KIDNEY FUNCTION
Creatinine: 1.0 mg/dL
Urea: 30 mg/dL
THYROID PROFILE
TSH: 2.5 mIU/L
Report generated for OCR testing.
All values are synthetic test data.
"""


# ==========================================
# 2. CER TEXT NORMALIZATION
# ==========================================

def normalize_text(text):
    """
    Normalize text for character-level comparison.
    Removes spaces and special characters.
    """

    if not text:
        return ""

    return re.sub(
        r"[^a-z0-9]",
        "",
        text.lower()
    )


# ==========================================
# 3. WORD TOKENIZATION
# ==========================================

def tokenize_text(text):
    """
    Convert text into comparable word tokens.
    Preserves decimal numbers such as 13.5 and 1.0.
    """

    if not text:
        return []

    return re.findall(
        r"[a-z]+|\d+(?:\.\d+)?",
        text.lower()
    )


# ==========================================
# 4. EDIT DISTANCE
# ==========================================

def edit_distance(first, second):
    """
    Calculate Levenshtein edit distance.

    Works with characters as well as word-token lists.
    """

    previous = list(range(len(second) + 1))

    for i, item1 in enumerate(first, start=1):

        current = [i]

        for j, item2 in enumerate(second, start=1):

            cost = 0 if item1 == item2 else 1

            current.append(
                min(
                    current[j - 1] + 1,
                    previous[j] + 1,
                    previous[j - 1] + cost
                )
            )

        previous = current

    return previous[-1]


# ==========================================
# 5. CHARACTER ERROR RATE
# ==========================================

def calculate_cer(reference, prediction):
    """
    CER = Character Edit Distance / Reference Characters * 100
    """

    reference = normalize_text(reference)
    prediction = normalize_text(prediction)

    if not reference:
        return None

    errors = edit_distance(
        reference,
        prediction
    )

    return round(
        errors / len(reference) * 100,
        2
    )


# ==========================================
# 6. WORD ERROR RATE
# ==========================================

def calculate_wer(reference, prediction):
    """
    WER = Word Edit Distance / Reference Words * 100
    """

    reference_tokens = tokenize_text(reference)
    prediction_tokens = tokenize_text(prediction)

    if not reference_tokens:
        return None

    errors = edit_distance(
        reference_tokens,
        prediction_tokens
    )

    return round(
        errors / len(reference_tokens) * 100,
        2
    )


# ==========================================
# 7. OCR BENCHMARK
# ==========================================

def run_benchmark():

    file_path = (
        PROJECT_DIR
        / "sample_reports"
        / "deskew_test.png"
    )

    if not file_path.exists():
        raise FileNotFoundError(
            f"Test image not found: {file_path}"
        )

    print("\nStarting OCR benchmark...")

    start = time.perf_counter()

    result = extract_text_from_report(
        str(file_path)
    )

    elapsed = time.perf_counter() - start

    if not result.get("pages"):
        raise RuntimeError(
            "OCR engine did not return any pages."
        )

    page = result["pages"][0]

    extracted_text = page.get("text", "")

    # Calculate evaluation metrics
    cer = calculate_cer(
        REFERENCE_TEXT,
        extracted_text
    )

    wer = calculate_wer(
        REFERENCE_TEXT,
        extracted_text
    )

    # Prepare benchmark results
    metrics = {
        "file": file_path.name,
        "status": result.get("status"),
        "ocr_confidence": page.get("confidence"),
        "cer_percent": cer,
        "wer_percent": wer,
        "processing_time_seconds": round(elapsed, 3),
        "needs_review": page.get("needs_review"),
        "reference_word_count": len(
            tokenize_text(REFERENCE_TEXT)
        ),
        "extracted_word_count": len(
            tokenize_text(extracted_text)
        )
    }

    # Print results
    print("\n========== OCR BENCHMARK ==========")

    print(
        json.dumps(
            metrics,
            indent=4,
            ensure_ascii=False
        )
    )

    # Save results
    output_path = (
        PROJECT_DIR
        / "sample_reports"
        / "benchmark_result.json"
    )

    with open(
        output_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            metrics,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\nBenchmark result saved successfully!")
    print(output_path)


# ==========================================
# 8. MAIN
# ==========================================

if __name__ == "__main__":
    run_benchmark()