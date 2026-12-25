
import re
from datetime import datetime

from reference_range import (
    extract_reference_range_after_match,
    detect_abnormality
)


# ==================================================
# 1. MEDICAL PARAMETERS
# ==================================================

PARAMETERS = {
    "age": {
        "patterns": [
            r"\bage\s*[:\-]?\s*(\d{1,3})\s*(?:years?|yrs?)?\b"
        ],
        "category": "Patient Information",
        "unit_required": False
    },

    "systolic_bp": {
        "patterns": [
            r"\bblood\s*pressure\s*[:\-]?\s*(\d{2,3})\s*/\s*\d{2,3}\s*(mmhg)?",
            r"\bbp\s*[:\-]?\s*(\d{2,3})\s*/\s*\d{2,3}\s*(mmhg)?",
            r"\bsystolic(?:\s+blood\s+pressure)?\s*[:\-]?\s*(\d{2,3})\s*(mmhg)?"
        ],
        "category": "Blood Pressure",
        "unit_required": False
    },

    "diastolic_bp": {
        "patterns": [
            r"\bblood\s*pressure\s*[:\-]?\s*\d{2,3}\s*/\s*(\d{2,3})\s*(mmhg)?",
            r"\bbp\s*[:\-]?\s*\d{2,3}\s*/\s*(\d{2,3})\s*(mmhg)?",
            r"\bdiastolic(?:\s+blood\s+pressure)?\s*[:\-]?\s*(\d{2,3})\s*(mmhg)?"
        ],
        "category": "Blood Pressure",
        "unit_required": False
    },

    "heart_rate": {
        "patterns": [
            r"\bheart\s*rate\s*[:\-]?\s*(\d{2,3})\s*(bpm)?",
            r"\bpulse\s*[:\-]?\s*(\d{2,3})\s*(bpm)?"
        ],
        "category": "Cardiac",
        "unit_required": False
    },

    "hemoglobin": {
        "patterns": [
            r"\bhemoglobin\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(g/dl)?",
            r"\bhaemoglobin\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(g/dl)?",
            r"\bhb\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(g/dl)?"
        ],
        "category": "CBC",
        "unit_required": True
    },

    "wbc": {
        "patterns": [
            r"\bwbc\s*[:\-]?\s*([\d,]+(?:\.\d+)?)\s*(10\^3/ul|10³/ul|k/ul|cells/ul)?",
            r"\bwhite\s+blood\s+cells?\s*[:\-]?\s*([\d,]+(?:\.\d+)?)\s*(10\^3/ul|10³/ul|k/ul|cells/ul)?"
        ],
        "category": "CBC",
        "unit_required": True
    },

    "rbc": {
        "patterns": [
            r"\brbc\s*[:\-]?\s*([\d,]+(?:\.\d+)?)\s*(10\^6/ul|10⁶/ul|million/ul)?",
            r"\bred\s+blood\s+cells?\s*[:\-]?\s*([\d,]+(?:\.\d+)?)\s*(10\^6/ul|10⁶/ul|million/ul)?"
        ],
        "category": "CBC",
        "unit_required": True
    },

    "platelets": {
        "patterns": [
            r"\bplatelets?\s*[:\-]?\s*([\d,]+(?:\.\d+)?)\s*(10\^3/ul|10³/ul|k/ul|cells/ul)?"
        ],
        "category": "CBC",
        "unit_required": True
    },

    "glucose": {
        "patterns": [
            r"\bblood\s+glucose\s*[:\-]?\s*([\d,]+(?:\.\d+)?)\s*(mg/dl|mmol/l)?",
            r"\bglucose\s*[:\-]?\s*([\d,]+(?:\.\d+)?)\s*(mg/dl|mmol/l)?",
            r"\bblood\s+sugar\s*[:\-]?\s*([\d,]+(?:\.\d+)?)\s*(mg/dl|mmol/l)?"
        ],
        "category": "Diabetes",
        "unit_required": True
    },

    "hba1c": {
        "patterns": [
            r"\bhba1c\s*[:\-]?\s*([\d.]+)\s*(%)?",
            r"\bglycated\s+hemoglobin\s*[:\-]?\s*([\d.]+)\s*(%)?"
        ],
        "category": "Diabetes",
        "unit_required": True
    },

    "total_cholesterol": {
        "patterns": [
            r"\b(?:total\s+)?cholesterol\s*[:\-]?\s*([\d,]+(?:\.\d+)?)\s*(mg/dl|mmol/l)?"
        ],
        "category": "Lipid Profile",
        "unit_required": True
    },

    "hdl": {
        "patterns": [
            r"\bhdl(?:\s+cholesterol)?\s*[:\-]?\s*([\d,]+(?:\.\d+)?)\s*(mg/dl|mmol/l)?"
        ],
        "category": "Lipid Profile",
        "unit_required": True
    },

    "ldl": {
        "patterns": [
            r"\bldl(?:\s+cholesterol)?\s*[:\-]?\s*([\d,]+(?:\.\d+)?)\s*(mg/dl|mmol/l)?"
        ],
        "category": "Lipid Profile",
        "unit_required": True
    },

    "triglycerides": {
        "patterns": [
            r"\btriglycerides?\s*[:\-]?\s*([\d,]+(?:\.\d+)?)\s*(mg/dl|mmol/l)?"
        ],
        "category": "Lipid Profile",
        "unit_required": True
    },

    "creatinine": {
        "patterns": [
            r"\bcreatinine\s*[:\-]?\s*([\d.]+)\s*(mg/dl|umol/l)?"
        ],
        "category": "Kidney Function",
        "unit_required": True
    },

    "urea": {
        "patterns": [
            r"\burea\s*[:\-]?\s*([\d.]+)\s*(mg/dl|mmol/l)?"
        ],
        "category": "Kidney Function",
        "unit_required": True
    },

    "tsh": {
        "patterns": [
            r"\btsh\s*[:\-]?\s*([\d.]+)\s*(miu/l|uiu/ml)?"
        ],
        "category": "Thyroid",
        "unit_required": True
    },

    "alt": {
        "patterns": [
            r"\balt(?:\s*\(sgpt\))?\s*[:\-]?\s*([\d.]+)\s*(u/l|iu/l)?",
            r"\bsgpt\s*[:\-]?\s*([\d.]+)\s*(u/l|iu/l)?"
        ],
        "category": "Liver Function",
        "unit_required": True
    },

    "ast": {
        "patterns": [
            r"\bast(?:\s*\(sgot\))?\s*[:\-]?\s*([\d.]+)\s*(u/l|iu/l)?",
            r"\bsgot\s*[:\-]?\s*([\d.]+)\s*(u/l|iu/l)?"
        ],
        "category": "Liver Function",
        "unit_required": True
    }
}


# ==================================================
# 2. ALLOWED UNITS
# ==================================================

ALLOWED_UNITS = {
    "g/dl",
    "mg/dl",
    "mmol/l",
    "umol/l",
    "mmhg",
    "bpm",
    "%",
    "u/l",
    "iu/l",
    "fl",
    "pg",
    "10^3/ul",
    "10^6/ul",
    "cells/ul",
    "million/ul",
    "miu/l",
    "uiu/ml",
    "k/ul"
}


def validate_unit(unit):
    if not unit:
        return None

    candidate = unit.strip().lower()
    candidate = candidate.replace("µ", "u")
    candidate = candidate.replace("μ", "u")
    candidate = candidate.replace(" ", "")
    candidate = candidate.replace("³", "^3")
    candidate = candidate.replace("⁶", "^6")

    if candidate in ALLOWED_UNITS:
        return candidate

    return None


# ==================================================
# 3. REPORT TYPE DETECTION
# ==================================================

REPORT_PATTERNS = {
    "CBC": r"\b(?:complete blood count|cbc|hemogram)\b",
    "Diabetes": r"\b(?:diabetes|blood glucose|hba1c|blood sugar)\b",
    "Lipid Profile": r"\b(?:lipid profile|lipid panel|total cholesterol|cholesterol)\b",
    "Kidney Function": r"\b(?:kidney function|renal function|kft|rft|creatinine)\b",
    "Liver Function": r"\b(?:liver function|lft|sgpt|sgot)\b",
    "Thyroid": r"\b(?:thyroid profile|thyroid function|tft|tsh)\b",
    "Cardiac": r"\b(?:cardiac profile|cardiac markers|heart rate|pulse)\b"
}


def detect_report_type(text, report_categories=None):
    if report_categories is not None:
        categories = [
            category for category in report_categories
            if category != "Patient Information"
        ]

        if len(categories) > 1:
            return "Multi-panel Medical Report"

        if len(categories) == 1:
            return categories[0]

    detected_types = []

    for report_type, pattern in REPORT_PATTERNS.items():
        if re.search(pattern, text, re.IGNORECASE):
            detected_types.append(report_type)

    if len(detected_types) > 1:
        return "Multi-panel Medical Report"

    if len(detected_types) == 1:
        return detected_types[0]

    if re.search(r"\bmedical laboratory report\b", text, re.IGNORECASE):
        return "Medical Laboratory Report"

    return None


# ==================================================
# 4. REPORT DATE DETECTION
# ==================================================

def detect_report_date(text):
    pattern = (
        r"\b(?:report date|collection date|date)"
        r"\s*[:\-]?\s*"
        r"(\d{1,4}[/-]\d{1,2}[/-]\d{1,4})\b"
    )

    match = re.search(pattern, text, re.IGNORECASE)

    if not match:
        return None

    date_value = match.group(1)

    formats = [
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%Y-%m-%d",
        "%d/%m/%y",
        "%d-%m-%y",
        "%Y/%m/%d"
    ]

    for date_format in formats:
        try:
            parsed_date = datetime.strptime(date_value, date_format)
            return parsed_date.strftime("%Y-%m-%d")
        except ValueError:
            continue

    return None


# ==================================================
# 5. PATIENT INFORMATION EXTRACTION
# ==================================================

def detect_patient_name(text):
    patterns = [
        r"\bpatient\s+name\s*[:\-]\s*([A-Za-z][A-Za-z .'-]{1,60})",
        r"\bname\s*[:\-]\s*([A-Za-z][A-Za-z .'-]{1,60})"
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            name = match.group(1).strip()

            name = re.split(
                r"\b(?:age|gender|sex|dob|date|patient\s+id|report\s+id)\b",
                name,
                maxsplit=1,
                flags=re.IGNORECASE
            )[0].strip()

            if name:
                return name

    return None


def detect_patient_gender(text):
    patterns = [
        r"\b(?:gender|sex)\s*[:\-]\s*(male|female|other)\b",
        r"\b(?:gender|sex)\s*[:\-]\s*(m|f)\b"
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            value = match.group(1).lower()

            gender_map = {
                "m": "Male",
                "male": "Male",
                "f": "Female",
                "female": "Female",
                "other": "Other"
            }

            return gender_map.get(value)

    return None


# ==================================================
# 6. NUMERIC VALUE NORMALIZATION
# ==================================================

def normalize_value(value):
    if value is None:
        return None

    cleaned_value = str(value).replace(",", "").strip()

    try:
        number = float(cleaned_value)

        if number.is_integer():
            return int(number)

        return number

    except (ValueError, TypeError):
        return None


# ==================================================
# 7. PARAMETER LABEL DEFINITIONS
# ==================================================

PARAMETER_LABELS = {
    "age": ["age"],
    "systolic_bp": ["blood pressure", "bp", "systolic"],
    "diastolic_bp": ["blood pressure", "bp", "diastolic"],
    "heart_rate": ["heart rate", "pulse"],
    "hemoglobin": ["hemoglobin", "haemoglobin", "hb"],
    "wbc": ["wbc", "white blood cells", "white blood cell"],
    "rbc": ["rbc", "red blood cells", "red blood cell"],
    "platelets": ["platelets", "platelet"],
    "glucose": ["blood glucose", "glucose", "blood sugar"],
    "hba1c": ["hba1c", "glycated hemoglobin"],
    "total_cholesterol": ["total cholesterol", "cholesterol"],
    "hdl": ["hdl"],
    "ldl": ["ldl"],
    "triglycerides": ["triglycerides", "triglyceride"],
    "creatinine": ["creatinine"],
    "urea": ["urea"],
    "tsh": ["tsh"],
    "alt": ["alt", "sgpt"],
    "ast": ["ast", "sgot"]
}


# ==================================================
# 8. WORD CONFIDENCE HELPERS
# ==================================================

def clean_word(word):
    return re.sub(r"[^a-z0-9./%]+", "", str(word).lower())


def find_parameter_label(words, parameter_name):
    labels = PARAMETER_LABELS.get(parameter_name, [])

    cleaned_words = [
        clean_word(word.get("text", ""))
        for word in words
    ]

    matches = []

    for label in labels:
        label_tokens = [
            clean_word(token)
            for token in label.split()
        ]

        if not label_tokens:
            continue

        token_count = len(label_tokens)

        for index in range(len(cleaned_words) - token_count + 1):
            if cleaned_words[index:index + token_count] == label_tokens:
                matches.append((index, token_count))

    if not matches:
        return None

    return max(matches, key=lambda item: item[1])


def match_value_word(candidate, expected, parameter_name):
    if candidate == expected:
        return True

    if parameter_name == "systolic_bp":
        return candidate.startswith(expected + "/")

    if parameter_name == "diastolic_bp":
        return candidate.endswith("/" + expected)

    return False


def get_parameter_word_confidence(
    page,
    parameter_name,
    original_value,
    unit
):
    words = page.get("word_confidence", [])
    page_confidence = page.get("confidence")

    if not words:
        return page_confidence, []

    label_match = find_parameter_label(words, parameter_name)

    if label_match is None:
        return page_confidence, []

    label_index, label_length = label_match

    relevant_indices = list(
        range(label_index, label_index + label_length)
    )

    expected_value = clean_word(original_value)
    search_start = label_index + label_length
    value_index = None

    for index in range(search_start, min(search_start + 6, len(words))):
        candidate = clean_word(words[index].get("text", ""))

        if match_value_word(candidate, expected_value, parameter_name):
            value_index = index
            break

    if value_index is None:
        return page_confidence, []

    relevant_indices.append(value_index)

    if (
        PARAMETERS[parameter_name].get("unit_required", False)
        and value_index + 1 < len(words)
    ):
        next_word = words[value_index + 1].get("text", "")

        if clean_word(next_word):
            relevant_indices.append(value_index + 1)

    confidences = []

    for index in relevant_indices:
        try:
            confidence_value = float(words[index]["confidence"])

            if confidence_value >= 0:
                confidences.append(confidence_value)

        except (ValueError, TypeError, KeyError):
            continue

    if not confidences:
        return page_confidence, []

    parameter_confidence = round(min(confidences), 2)

    return parameter_confidence, confidences


# ==================================================
# 9. MANUAL REVIEW VALIDATION
# ==================================================

def requires_manual_review(
    page,
    parameter_config,
    unit,
    word_confidences
):
    page_confidence = page.get("confidence")

    if page.get("needs_review", False):
        return True

    if page.get("method") == "ocr":
        if page_confidence is None or page_confidence < 85:
            return True

    if word_confidences:
        if min(word_confidences) < 80:
            return True

    if parameter_config.get("unit_required", False) and unit is None:
        return True

    return False


# ==================================================
# 10. EXTRACT PARAMETERS FROM ONE PAGE
# ==================================================

def extract_parameters_from_page(page):
    extracted_parameters = []

    page_text = page.get("text", "")
    page_number = page.get("page_number")

    for parameter_name, config in PARAMETERS.items():
        for pattern in config["patterns"]:
            match = re.search(pattern, page_text, re.IGNORECASE)

            if not match:
                continue

            original_value = match.group(1)
            normalized_value = normalize_value(original_value)

            if normalized_value is None:
                continue

            raw_unit = match.group(2) if len(match.groups()) >= 2 else None
            unit = validate_unit(raw_unit)

            parameter_confidence, word_confidences = (
                get_parameter_word_confidence(
                    page,
                    parameter_name,
                    original_value,
                    unit
                )
            )

            manual_review = requires_manual_review(
                page,
                config,
                unit,
                word_confidences
            )

            # Use only the reference range printed next to this result.
            reference_range = extract_reference_range_after_match(
                page_text,
                match
            )
            abnormality_indicator = detect_abnormality(
                normalized_value,
                reference_range
            )

            extracted_parameters.append({
                "parameter_name": parameter_name,
                "category": config["category"],
                "original_value": original_value,
                "normalized_value": normalized_value,
                "unit": unit,
                "reference_range": reference_range,
                "abnormality_indicator": abnormality_indicator,
                "source_page": page_number,
                "extraction_confidence": parameter_confidence,
                "manual_review_required": manual_review
            })

            break

    return extracted_parameters


def build_medical_summary(parameters):
    """Summarize extracted results without making a medical diagnosis.

    Only statuses produced by comparison with a reference range printed
    in the report are counted. Missing ranges remain UNKNOWN.
    """
    status_counts = {
        "NORMAL": 0,
        "LOW": 0,
        "HIGH": 0,
        "UNKNOWN": 0
    }

    reference_range_unavailable_count = 0
    manual_review_count = 0

    for parameter in parameters:
        status = str(
            parameter.get("abnormality_indicator") or "UNKNOWN"
        ).upper()

        if status not in status_counts:
            status = "UNKNOWN"

        status_counts[status] += 1

        if parameter.get("reference_range") is None:
            reference_range_unavailable_count += 1

        if parameter.get("manual_review_required", False):
            manual_review_count += 1

    total_parameters = len(parameters)
    outside_reference_range_count = (
        status_counts["LOW"] + status_counts["HIGH"]
    )

    return {
        "total_parameters": total_parameters,
        "normal_count": status_counts["NORMAL"],
        "low_count": status_counts["LOW"],
        "high_count": status_counts["HIGH"],
        "unknown_count": status_counts["UNKNOWN"],
        "reference_range_unavailable_count": reference_range_unavailable_count,
        "outside_reference_range_count": outside_reference_range_count,
        "manual_review_count": manual_review_count,
        "comparison_basis": "Reference ranges printed in the report only; not a diagnosis."
    }


# ==================================================
# 11. MAIN MEDICAL EXTRACTION FUNCTION
# ==================================================

def extract_medical_data(ocr_result):
    if not isinstance(ocr_result, dict):
        raise TypeError("OCR result must be a dictionary.")

    pages = ocr_result.get("pages", [])

    if not isinstance(pages, list):
        raise ValueError("OCR result pages must be a list.")

    all_text = "\n".join(
        page.get("text", "")
        for page in pages
        if isinstance(page, dict)
    )

    report_date = detect_report_date(all_text)
    patient_name = detect_patient_name(all_text)
    patient_gender = detect_patient_gender(all_text)

    extracted_parameters = []
    patient_age = None

    for page in pages:
        if not isinstance(page, dict):
            continue

        page_parameters = extract_parameters_from_page(page)

        for parameter in page_parameters:
            if parameter["parameter_name"] == "age":
                if patient_age is None:
                    patient_age = parameter["normalized_value"]
            else:
                extracted_parameters.append(parameter)

    report_categories = list(dict.fromkeys(
        parameter["category"]
        for parameter in extracted_parameters
    ))

    report_type = detect_report_type(
        all_text,
        report_categories
    )

    return {
        "report_type": report_type,
        "report_categories": report_categories,
        "report_date": report_date,

        "patient_information": {
            "name": patient_name,
            "age": patient_age,
            "gender": patient_gender
        },

        "parameters": extracted_parameters,

        "summary": build_medical_summary(extracted_parameters),

        "metadata": {
            "source_file": ocr_result.get("file_name"),
            "total_pages": ocr_result.get("total_pages"),
            "ocr_status": ocr_result.get("status"),
            "extraction_engine": "CV-HEART Medical Extractor",
            "extraction_time": datetime.now().isoformat(
                timespec="seconds"
            )
        }
    }
