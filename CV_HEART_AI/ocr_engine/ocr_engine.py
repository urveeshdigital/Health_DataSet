import os
import re
import time
import shutil

import cv2
import pymupdf as fitz
import numpy as np
import pytesseract

from PIL import Image, ImageOps
from pytesseract import Output

try:
    from .table_extractor import extract_table_from_words
except ImportError:
    # Supports direct execution from the project root as well as package imports.
    from ocr_engine.table_extractor import extract_table_from_words


# ==================================================
# 1. CONFIGURATION
# ==================================================

# You can override this path with the TESSERACT_CMD environment variable.
DEFAULT_TESSERACT_CMD = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
CONFIGURED_TESSERACT_CMD = os.getenv("TESSERACT_CMD")

if CONFIGURED_TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = CONFIGURED_TESSERACT_CMD
elif os.path.isfile(DEFAULT_TESSERACT_CMD):
    pytesseract.pytesseract.tesseract_cmd = DEFAULT_TESSERACT_CMD
else:
    discovered_tesseract = shutil.which("tesseract")
    if discovered_tesseract:
        pytesseract.pytesseract.tesseract_cmd = discovered_tesseract

SUPPORTED_FORMATS = {".pdf", ".jpg", ".jpeg", ".png"}

OCR_LANGUAGE = os.getenv("OCR_LANGUAGE", "eng")
OCR_CONFIG = "--oem 3 --psm 4"
TABLE_OCR_CONFIG = os.getenv("TABLE_OCR_CONFIG", "--oem 3 --psm 11")
OSD_CONFIG = "--psm 0"

MIN_TEXT_LENGTH = 30
MIN_OCR_CONFIDENCE = 85
MIN_ORIENTATION_CONFIDENCE = 15.0
MIN_DESKEW_ANGLE = 0.5
MAX_DESKEW_ANGLE = 7.0

PDF_RENDER_DPI = 250
TARGET_IMAGE_WIDTH = 1800


# ==================================================
# 2. FILE VALIDATION
# ==================================================

def validate_file(file_path):
    """Validate that the input exists, is a file and has a supported format."""

    if not isinstance(file_path, (str, os.PathLike)):
        raise TypeError("file_path must be a string or path-like object.")

    file_path = os.fspath(file_path)

    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    if not os.path.isfile(file_path):
        raise ValueError(f"Path is not a file: {file_path}")

    extension = os.path.splitext(file_path)[1].lower()

    if extension not in SUPPORTED_FORMATS:
        raise ValueError(f"Unsupported file format: {extension}")

    return extension


# ==================================================
# 3. AUTOMATIC ORIENTATION DETECTION
# ==================================================

def correct_image_orientation(image):
    """
    Detect and correct 90/180/270-degree page rotation with Tesseract OSD.

    Rotation is applied only when orientation confidence reaches the configured
    threshold. Low-confidence or failed OSD detection leaves the image unchanged.
    """

    image = ImageOps.exif_transpose(image).convert("RGB")

    orientation_info = {
        "detected_orientation_degrees": None,
        "suggested_rotation_degrees": None,
        "orientation_confidence": None,
        "rotation_applied_degrees": 0,
        "confidence_threshold": MIN_ORIENTATION_CONFIDENCE,
        "status": "not_detected",
        "needs_review": True
    }

    try:
        osd_result = pytesseract.image_to_osd(
            image,
            lang="osd",
            config=OSD_CONFIG,
            output_type=Output.DICT
        )

        orientation = int(osd_result.get("orientation", 0))
        rotation = int(osd_result.get("rotate", 0)) % 360
        confidence = float(osd_result.get("orientation_conf", 0.0))

        orientation_info.update({
            "detected_orientation_degrees": orientation,
            "suggested_rotation_degrees": rotation,
            "orientation_confidence": round(confidence, 2)
        })

        if rotation not in (0, 90, 180, 270):
            orientation_info["status"] = "invalid_rotation_result"
            return image, orientation_info

        if confidence < MIN_ORIENTATION_CONFIDENCE:
            orientation_info["status"] = (
                "low_confidence" if rotation else "uncertain"
            )
            return image, orientation_info

        if rotation == 0:
            orientation_info["status"] = "confirmed_upright"
            orientation_info["needs_review"] = False
            return image, orientation_info

        # PIL uses counter-clockwise angles; negate Tesseract's clockwise correction.
        image = image.rotate(-rotation, expand=True)

        orientation_info.update({
            "rotation_applied_degrees": rotation,
            "status": "corrected",
            "needs_review": False
        })

        return image, orientation_info

    except pytesseract.TesseractError as exc:
        error_message = str(exc).lower()
        if "too few characters" in error_message:
            orientation_info["status"] = "insufficient_text"
        else:
            orientation_info["status"] = "detection_failed"
        return image, orientation_info

    except (pytesseract.TesseractNotFoundError, OSError, ValueError, TypeError, KeyError):
        orientation_info["status"] = "detection_failed"
        return image, orientation_info


# ==================================================
# 4. AUTOMATIC DESKEWING
# ==================================================

def deskew_image(image):
    """
    Estimate and correct small document skew using OpenCV.

    Only applies corrections between MIN_DESKEW_ANGLE and
    MAX_DESKEW_ANGLE. Larger angles are left unchanged because they may
    represent a 90-degree orientation issue or an unreliable estimate.
    """

    image = ImageOps.exif_transpose(image).convert("RGB")
    image_array = np.array(image)
    gray = cv2.cvtColor(image_array, cv2.COLOR_RGB2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)

    _, binary = cv2.threshold(
        blurred,
        0,
        255,
        cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
    )

    # np.where returns (row, column) coordinates. This convention is used
    # with minAreaRect for the correction-angle calculation below.
    coordinates = np.column_stack(np.where(binary > 0))

    deskew_info = {
        "estimated_skew_degrees": None,
        "estimated_correction_angle_degrees": None,
        "rotation_applied_degrees": 0.0,
        "minimum_angle_threshold": MIN_DESKEW_ANGLE,
        "maximum_angle_threshold": MAX_DESKEW_ANGLE,
        "status": "not_detected",
        "needs_review": False
    }

    # Avoid estimating an angle from blank or nearly blank images.
    if coordinates.shape[0] < 100:
        deskew_info["status"] = "insufficient_foreground_pixels"
        deskew_info["needs_review"] = True
        return image, deskew_info

    try:
        raw_angle = float(cv2.minAreaRect(coordinates)[-1])

        if raw_angle < -45.0:
            correction_angle = -(90.0 + raw_angle)
        else:
            correction_angle = -raw_angle

        skew_angle = -correction_angle

        deskew_info.update({
            "estimated_skew_degrees": round(skew_angle, 2),
            "estimated_correction_angle_degrees": round(correction_angle, 2)
        })

        absolute_angle = abs(correction_angle)

        if absolute_angle < MIN_DESKEW_ANGLE:
            deskew_info["status"] = "no_significant_skew"
            return image, deskew_info

        if absolute_angle > MAX_DESKEW_ANGLE:
            deskew_info["status"] = "skew_exceeds_safe_limit"
            deskew_info["needs_review"] = True
            return image, deskew_info

        height, width = image_array.shape[:2]
        center = (width / 2.0, height / 2.0)

        # OpenCV's positive angle convention differs from the correction
        # direction derived from the (row, column) coordinates above.
        matrix = cv2.getRotationMatrix2D(
            center,
            correction_angle,
            1.0
        )

        # Expand the canvas so correction does not crop document corners.
        cosine = abs(matrix[0, 0])
        sine = abs(matrix[0, 1])
        new_width = int((height * sine) + (width * cosine))
        new_height = int((height * cosine) + (width * sine))

        matrix[0, 2] += (new_width / 2.0) - center[0]
        matrix[1, 2] += (new_height / 2.0) - center[1]

        corrected_array = cv2.warpAffine(
            image_array,
            matrix,
            (new_width, new_height),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(255, 255, 255)
        )

        deskew_info.update({
            "rotation_applied_degrees": round(correction_angle, 2),
            "status": "corrected"
        })

        return Image.fromarray(corrected_array), deskew_info

    except (cv2.error, ValueError, TypeError, OverflowError):
        deskew_info["status"] = "detection_failed"
        deskew_info["needs_review"] = True
        return image, deskew_info


# ==================================================
# 4. IMAGE PREPROCESSING
# ==================================================

def preprocess_image(image):
    """Prepare an image for OCR using grayscale, contrast, denoising and sharpening."""

    if isinstance(image, (str, os.PathLike)):
        with Image.open(image) as opened_image:
            image = opened_image.copy()

    image = ImageOps.exif_transpose(image)
    image = image.convert("RGB")

    image_array = np.array(image)
    gray = cv2.cvtColor(image_array, cv2.COLOR_RGB2GRAY)

    # Enlarge small images to help OCR read small characters.
    height, width = gray.shape
    if width < TARGET_IMAGE_WIDTH:
        scale = TARGET_IMAGE_WIDTH / width
        new_width = TARGET_IMAGE_WIDTH
        new_height = max(1, int(height * scale))
        gray = cv2.resize(
            gray,
            (new_width, new_height),
            interpolation=cv2.INTER_CUBIC
        )

    # Improve local contrast.
    clahe = cv2.createCLAHE(
        clipLimit=2.0,
        tileGridSize=(8, 8)
    )
    enhanced = clahe.apply(gray)

    # Reduce image noise.
    denoised = cv2.fastNlMeansDenoising(
        enhanced,
        None,
        10,
        7,
        21
    )

    # Sharpen text edges.
    kernel = np.array([
        [0, -1, 0],
        [-1, 5, -1],
        [0, -1, 0]
    ])
    sharpened = cv2.filter2D(denoised, -1, kernel)

    return Image.fromarray(sharpened)


# ==================================================
# 5. TEXT NORMALIZATION
# ==================================================

def normalize_text(text):
    if not text:
        return ""

    text = text.replace("\x0c", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


# ==================================================
# 6. WORD-LEVEL OCR CONFIDENCE
# ==================================================

def extract_word_confidence(image):
    """Return recognized words, their confidence and their bounding boxes."""

    data = pytesseract.image_to_data(
        image,
        lang=OCR_LANGUAGE,
        config=OCR_CONFIG,
        output_type=Output.DICT
    )

    word_details = []
    valid_confidences = []

    for index in range(len(data.get("text", []))):
        word = data["text"][index].strip()
        if not word:
            continue

        try:
            confidence = float(data["conf"][index])
        except (ValueError, TypeError, KeyError):
            continue

        # Tesseract uses negative confidence values for non-word entries.
        if confidence < 0:
            continue

        valid_confidences.append(confidence)

        word_details.append({
            "text": word,
            "confidence": round(confidence, 2),
            "position": {
                "left": int(data["left"][index]),
                "top": int(data["top"][index]),
                "width": int(data["width"][index]),
                "height": int(data["height"][index])
            },
            # Tesseract hierarchy helps downstream code group words by lines/blocks.
            "block_number": int(data["block_num"][index]),
            "paragraph_number": int(data["par_num"][index]),
            "line_number": int(data["line_num"][index]),
            "word_number": int(data["word_num"][index])
        })

    average_confidence = None
    if valid_confidences:
        average_confidence = round(
            sum(valid_confidences) / len(valid_confidences),
            2
        )

    return word_details, average_confidence


# ==================================================
# 7. TABLE WORD EXTRACTION
# ==================================================

def extract_table_words(image):
    """Run table-oriented OCR and return words with bounding-box positions."""

    data = pytesseract.image_to_data(
        image,
        lang=OCR_LANGUAGE,
        config=TABLE_OCR_CONFIG,
        output_type=Output.DICT
    )

    words = []
    for index, raw_text in enumerate(data.get("text", [])):
        word = str(raw_text).strip()
        if not word:
            continue

        try:
            confidence = float(data["conf"][index])
        except (ValueError, TypeError, KeyError, IndexError):
            continue

        if confidence < 0:
            continue

        words.append({
            "text": word,
            "confidence": round(confidence, 2),
            "position": {
                "left": int(data["left"][index]),
                "top": int(data["top"][index]),
                "width": int(data["width"][index]),
                "height": int(data["height"][index])
            }
        })

    return words


def extract_tables_from_image(image, page_number=1):
    """Detect supported medical lab tables using table-oriented OCR."""

    try:
        table_words = extract_table_words(image)
        return extract_table_from_words(
            table_words,
            page_number=page_number
        )
    except (
        pytesseract.TesseractError,
        pytesseract.TesseractNotFoundError,
        OSError,
        ValueError,
        TypeError
    ):
        # Table detection is supplemental: failure must not discard OCR text.
        return []


# ==================================================
# 8. OCR EXTRACTION
# ==================================================

def extract_ocr_text(image, page_number=1):
    """Apply orientation detection, preprocess the image and extract OCR text."""

    oriented_image, orientation_info = correct_image_orientation(image)
    deskewed_image, deskew_info = deskew_image(oriented_image)
    processed_image = preprocess_image(deskewed_image)

    text = pytesseract.image_to_string(
        processed_image,
        lang=OCR_LANGUAGE,
        config=OCR_CONFIG
    )

    word_confidence, average_confidence = extract_word_confidence(
        processed_image
    )

    # Run a separate table-oriented pass (PSM 11 by default). This preserves
    # the existing page text while adding structured table output when detected.
    tables = extract_tables_from_image(
        processed_image,
        page_number=page_number
    )

    return {
        "text": normalize_text(text),
        "confidence": average_confidence,
        "word_confidence": word_confidence,
        "tables": tables,
        "orientation": orientation_info,
        "deskew": deskew_info
    }


# ==================================================
# 8. PDF PAGE EXTRACTION
# ==================================================

def extract_pdf_pages(file_path):
    """Extract digital text or OCR text from each PDF page."""

    extracted_pages = []
    document = fitz.open(file_path)

    try:
        for page_index, page in enumerate(document):
            start_time = time.time()
            page_number = page_index + 1

            # First try native text extraction from digitally generated PDFs.
            digital_text = normalize_text(page.get_text("text"))

            if len(digital_text) >= MIN_TEXT_LENGTH:
                page_result = {
                    "page_number": page_number,
                    "text": digital_text,
                    "confidence": None,
                    "word_confidence": [],
                    "tables": [],
                    "method": "digital_text",
                    "orientation": {
                        "detected_orientation_degrees": None,
                        "suggested_rotation_degrees": None,
                        "orientation_confidence": None,
                        "rotation_applied_degrees": 0,
                        "confidence_threshold": MIN_ORIENTATION_CONFIDENCE,
                        "status": "not_required_digital_text",
                        "needs_review": False
                    },
                    "processing_time_seconds": round(time.time() - start_time, 3),
                    "needs_review": False
                }

            else:
                # Render scanned PDF page to an image before OCR.
                zoom = PDF_RENDER_DPI / 72
                matrix = fitz.Matrix(zoom, zoom)
                pixmap = page.get_pixmap(matrix=matrix, alpha=False)

                image = Image.frombytes(
                    "RGB",
                    [pixmap.width, pixmap.height],
                    pixmap.samples
                )

                ocr_result = extract_ocr_text(image, page_number=page_number)
                confidence = ocr_result["confidence"]

                needs_review = (
                    not ocr_result["text"]
                    or confidence is None
                    or confidence < MIN_OCR_CONFIDENCE
                )

                page_result = {
                    "page_number": page_number,
                    "text": ocr_result["text"],
                    "confidence": confidence,
                    "word_confidence": ocr_result["word_confidence"],
                    "tables": ocr_result["tables"],
                    "method": "ocr",
                    "orientation": ocr_result["orientation"],
                    "deskew": ocr_result["deskew"],
                    "processing_time_seconds": round(time.time() - start_time, 3),
                    "needs_review": needs_review
                }

            extracted_pages.append(page_result)

    finally:
        document.close()

    return extracted_pages


# ==================================================
# 9. IMAGE FILE EXTRACTION
# ==================================================

def extract_image_file(file_path):
    """Extract text and confidence from JPG, JPEG or PNG images."""

    start_time = time.time()

    with Image.open(file_path) as opened_image:
        image = opened_image.copy()

    ocr_result = extract_ocr_text(image, page_number=1)
    confidence = ocr_result["confidence"]

    needs_review = (
        not ocr_result["text"]
        or confidence is None
        or confidence < MIN_OCR_CONFIDENCE
    )

    page_result = {
        "page_number": 1,
        "text": ocr_result["text"],
        "confidence": confidence,
        "word_confidence": ocr_result["word_confidence"],
        "tables": ocr_result["tables"],
        "method": "ocr",
        "orientation": ocr_result["orientation"],
        "deskew": ocr_result["deskew"],
        "processing_time_seconds": round(time.time() - start_time, 3),
        "needs_review": needs_review
    }

    return [page_result]


# ==================================================
# 10. MAIN OCR FUNCTION
# ==================================================

def extract_text_from_report(file_path: str) -> dict:
    """Public OCR entry point for PDF, JPG, JPEG and PNG files."""

    total_start_time = time.time()
    extension = validate_file(file_path)

    if extension == ".pdf":
        pages = extract_pdf_pages(file_path)
    else:
        pages = extract_image_file(file_path)

    total_pages = len(pages)

    if not pages or not any(page["text"] for page in pages):
        status = "failed"
    elif any(page["needs_review"] for page in pages):
        status = "completed_with_warnings"
    else:
        status = "completed"

    return {
        "file_name": os.path.basename(os.fspath(file_path)),
        "file_type": extension,
        "total_pages": total_pages,
        "pages": pages,
        "processing_time_seconds": round(time.time() - total_start_time, 3),
        "status": status
    }


# ==================================================
# 11. DIRECT TEST
# ==================================================

if __name__ == "__main__":
    import json

    test_file = os.path.join(
        "sample_reports",
        "image_test.png"
    )

    result = extract_text_from_report(test_file)

    print(json.dumps(result, indent=4, ensure_ascii=False))
