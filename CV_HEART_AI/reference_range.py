import re


def _make_range(low, high, raw_text=None):
    """Create a normalized range dictionary, or None if it is invalid."""
    try:
        low = float(low)
        high = float(high)
    except (TypeError, ValueError):
        return None

    if low > high:
        return None

    return {
        "low": low,
        "high": high,
        "raw_text": raw_text
    }


def extract_reference_ranges(text):
    """
    Extract a parameter's reference range when the result and range
    appear together in the report.

    Supported examples:
        Hemoglobin: 13.5 g/dL (12 - 16)
        Hemoglobin: 13.5 g/dL 12 - 16
        Glucose: 110 mg/dL Reference Range: 70 - 100

    This function does not apply generic medical ranges.
    """
    reference_ranges = {}

    # The range can be parenthesized, explicitly labelled, or printed
    # directly after the result and unit. Horizontal whitespace is used
    # so a label cannot accidentally consume text from another line.
    pattern = re.compile(
        r"(?P<label>[A-Za-z][A-Za-z0-9 /().-]{1,45}?)"
        r"[ \t]*:[ \t]*"
        r"(?P<result>\d+(?:\.\d+)?)"
        r"[ \t]*(?:[A-Za-z%/µμ0-9^³⁶]+)?[ \t]*"
        r"(?:"
        r"\([ \t]*(?P<low1>\d+(?:\.\d+)?)[ \t]*[-–][ \t]*"
        r"(?P<high1>\d+(?:\.\d+)?)[ \t]*\)"
        r"|"
        r"(?:(?:reference|normal)[ \t]+range[ \t]*[:\-]?[ \t]*)?"
        r"(?P<low2>\d+(?:\.\d+)?)[ \t]*[-–][ \t]*"
        r"(?P<high2>\d+(?:\.\d+)?)"
        r")",
        re.IGNORECASE
    )

    for match in pattern.finditer(text or ""):
        label = re.sub(r"\s+", " ", match.group("label")).strip().lower()
        low = match.group("low1") or match.group("low2")
        high = match.group("high1") or match.group("high2")

        reference_range = _make_range(low, high, match.group(0))
        if label and reference_range:
            reference_ranges[label] = reference_range

    return reference_ranges


def extract_reference_range_after_match(text, match):
    """Read a range printed immediately after a parameter's matched result."""
    if not text or match is None:
        return None

    tail = text[match.end():match.end() + 120]

    # Parenthesized range, for example: (12 - 16)
    parenthesized = re.match(
        r"\s*[\[(]\s*(\d+(?:\.\d+)?)\s*[-–]\s*"
        r"(\d+(?:\.\d+)?)\s*[\])]",
        tail
    )

    if parenthesized:
        return _make_range(
            parenthesized.group(1),
            parenthesized.group(2),
            parenthesized.group(0).strip()
        )

    # Explicitly labelled range, for example: Reference Range: 70 - 100
    labelled = re.match(
        r"\s*(?:[,;|]\s*)?(?:reference|normal)\s*range\s*"
        r"[:\-]?\s*(\d+(?:\.\d+)?)\s*[-–]\s*"
        r"(\d+(?:\.\d+)?)",
        tail,
        re.IGNORECASE
    )

    if labelled:
        return _make_range(
            labelled.group(1),
            labelled.group(2),
            labelled.group(0).strip()
        )

    return None


def detect_abnormality(value, reference_range):
    """Compare a result only with a reference range supplied by the report."""
    if value is None or reference_range is None:
        return "UNKNOWN"

    try:
        numeric_value = float(value)
        low = float(reference_range["low"])
        high = float(reference_range["high"])
    except (ValueError, TypeError, KeyError):
        return "UNKNOWN"

    if low > high:
        return "UNKNOWN"
    if numeric_value < low:
        return "LOW"
    if numeric_value > high:
        return "HIGH"
    return "NORMAL"


def analyze_parameter(value, reference_range):
    """Return a result, its supplied range, and a comparison status."""
    return {
        "value": value,
        "reference_range": reference_range,
        "abnormality_indicator": detect_abnormality(value, reference_range)
    }
