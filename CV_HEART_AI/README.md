
# CV-HEART AI – OCR Engine

## 1. Overview

The CV-HEART OCR Engine is a reusable Python component designed to extract text from medical reports.

It supports:
- Digitally generated PDF files.
- Scanned PDF documents.
- JPG, JPEG and PNG images.
- Multi-page PDF processing.
- OCR confidence measurement.
- Automatic orientation detection.
- Deskewing of slightly tilted documents.
- Manual review flags for uncertain extraction.

## 2. Technologies

- Python
- Tesseract OCR
- PyMuPDF
- Pytesseract
- OpenCV
- Pillow
- NumPy

## 3. Project Structure

```text
CV_HEART_AI/
│
├── ocr_engine/
│   ├── __init__.py
│   └── ocr_engine.py
│
├── medical_extractor/
│   ├── __init__.py
│   └── medical_extractor.py
│
├── tests/
│   └── test_ocr_engine.py
│
├── sample_reports/
│
├── requirements.txt
├── .env.example
└── README.md
```

## 4. Installation

### Step 1: Create Virtual Environment

```powershell
python -m venv .venv
```

### Step 2: Activate Environment

```powershell
.venv\Scripts\Activate.ps1
```

### Step 3: Install Python Dependencies

```powershell
pip install -r requirements.txt
```

### Step 4: Install Tesseract OCR

Install Tesseract OCR separately on Windows.

Verify installation:

```powershell
tesseract --version
```

Required language packages:
- eng
- osd

Verify languages:

```powershell
tesseract --list-langs
```

## 5. Configuration

Set environment variables in PowerShell:

```powershell
$env:TESSERACT_CMD = "C:\Program Files\Tesseract-OCR\tesseract.exe"

$env:OCR_LANGUAGE = "eng"
```

`.env.example` provides a configuration template. The Python component reads environment variables using `os.getenv()`; it does not automatically load `.env` files.

## 6. Main OCR Function

```python
from ocr_engine.ocr_engine import extract_text_from_report

result = extract_text_from_report(
    "sample_reports/sample.pdf"
)

print(result)
```

Required function:

```python
def extract_text_from_report(file_path: str) -> dict:
    pass
```

## 7. Output Structure

```json
{
    "file_name": "medical_report.pdf",
    "file_type": ".pdf",
    "total_pages": 1,
    "pages": [
        {
            "page_number": 1,
            "text": "Medical report text",
            "confidence": 95.5,
            "word_confidence": [],
            "method": "ocr",
            "processing_time_seconds": 2.5,
            "needs_review": false
        }
    ],
    "processing_time_seconds": 2.8,
    "status": "completed"
}
```

For digitally generated PDFs, confidence may be null because native digital text extraction does not use OCR.

## 8. Confidence Handling

The OCR Engine calculates word-level and page-level confidence for OCR-extracted images.

Current minimum OCR confidence threshold:

```python
MIN_OCR_CONFIDENCE = 85
```

Pages with low confidence are marked for manual review.

This confidence score is an OCR engine signal, not a guarantee of medical accuracy.

## 9. Rotation and Deskewing

The OCR Engine includes:
- Tesseract OSD-based orientation detection.
- Confidence-based rotation correction.
- Low-confidence rotation protection.
- OpenCV-based skew detection.
- Small-angle deskewing.

Uncertain orientation detection should be reviewed rather than blindly corrected.

## 10. Supported File Formats

| Format | Support |
|---|---|
| PDF | Yes |
| JPG | Yes |
| JPEG | Yes |
| PNG | Yes |

## 11. Testing

Run OCR-specific tests:

```powershell
python -m unittest discover -s tests -p "test_ocr_engine.py" -v
```

Run the complete project test suite:

```powershell
python -m unittest discover -s tests -v
```

The current project regression suite has 48 passing tests.

## 12. Backend Integration

The backend developer can import the reusable OCR function:

```python
from ocr_engine.ocr_engine import extract_text_from_report

ocr_result = extract_text_from_report(
    uploaded_file_path
)
```

The resulting dictionary can be passed to the medical extraction component:

```python
from medical_extractor.medical_extractor import extract_medical_data

medical_result = extract_medical_data(ocr_result)
```

The OCR component does not implement APIs, authentication, database storage, file uploads or mobile application functionality.

## 13. Error Handling

The component identifies:
- Missing files.
- Unsupported file extensions.
- Corrupt PDF documents.
- OCR failures and uncertain extraction.

Callers should handle exceptions and flag uncertain results for review.

## 14. Current Limitations

- Complex medical table reconstruction is not fully implemented.
- Very blurred documents can produce unreliable OCR.
- Deskewing and rotation require further validation on real-world reports.
- OCR confidence does not guarantee correctness of extracted medical values.
- Accuracy benchmarking on a representative medical dataset is pending.

## 15. Developer Responsibility

Developer 1 is responsible for the OCR and document text extraction component only.

Backend APIs, authentication, database models, file storage and mobile integration are handled separately.
