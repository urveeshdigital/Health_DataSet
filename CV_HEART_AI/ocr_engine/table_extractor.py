def _word_center(word):
    position = word.get("position", {})

    return (
        position.get("left", 0)
        + position.get("width", 0) / 2
    )


def _group_words_by_line(words, tolerance=30):
    """
    Group OCR words that belong to approximately
    the same horizontal line.
    """

    valid_words = [
        word for word in words
        if isinstance(word, dict)
        and word.get("text", "").strip()
        and isinstance(word.get("position"), dict)
    ]

    valid_words.sort(
        key=lambda word: word["position"].get("top", 0)
    )

    lines = []

    for word in valid_words:

        top = word["position"].get("top", 0)

        if not lines:
            lines.append([word])
            continue

        last_line = lines[-1]

        average_top = sum(
            item["position"].get("top", 0)
            for item in last_line
        ) / len(last_line)

        if abs(top - average_top) <= tolerance:
            last_line.append(word)
        else:
            lines.append([word])

    for line in lines:
        line.sort(key=_word_center)

    return lines


def _find_table_header(lines):
    """
    Identify the four medical table columns:
    Test Name, Result, Unit and Reference Range.
    """

    for line in lines:

        tokens = [
            word["text"].strip().upper()
            for word in line
        ]

        required = [
            "TEST",
            "NAME",
            "RESULT",
            "UNIT",
            "REFERENCE",
            "RANGE"
        ]

        if not all(token in tokens for token in required):
            continue

        def get_center(names):

            selected = [
                word for word in line
                if word["text"].strip().upper() in names
            ]

            if not selected:
                return None

            return sum(
                _word_center(word)
                for word in selected
            ) / len(selected)

        anchors = {
            "test_name": get_center({"TEST", "NAME"}),
            "result": get_center({"RESULT"}),
            "unit": get_center({"UNIT"}),
            "reference_range": get_center(
                {"REFERENCE", "RANGE"}
            )
        }

        if any(value is None for value in anchors.values()):
            continue

        return line, anchors

    return None, None


def extract_table_from_words(
    word_confidence,
    page_number=1,
    line_tolerance=30,
    confidence_threshold=85.0
):
    """
    Reconstruct a simple four-column medical laboratory
    table using OCR word positions.

    Original OCR values are preserved.
    No medical values are automatically corrected.

    Returns:
        List containing detected medical table structures.
    """

    if not isinstance(word_confidence, list):
        return []

    if not word_confidence:
        return []

    lines = _group_words_by_line(
        word_confidence,
        tolerance=line_tolerance
    )

    header_line, anchors = _find_table_header(lines)

    if header_line is None:
        return []

    header_y = max(
        word["position"].get("top", 0)
        + word["position"].get("height", 0)
        for word in header_line
    )

    columns = [
        "test_name",
        "result",
        "unit",
        "reference_range"
    ]

    boundaries = [
        (
            anchors["test_name"]
            + anchors["result"]
        ) / 2,

        (
            anchors["result"]
            + anchors["unit"]
        ) / 2,

        (
            anchors["unit"]
            + anchors["reference_range"]
        ) / 2
    ]

    rows = []

    for line in lines:

        if line is header_line:
            continue

        line_top = min(
            word["position"].get("top", 0)
            for word in line
        )

        # Ignore the header and content above it.
        if line_top <= header_y:
            continue

        cells = {
            column: []
            for column in columns
        }

        # Assign each word to its nearest table column.
        for word in line:

            center = _word_center(word)

            if center < boundaries[0]:
                column = "test_name"

            elif center < boundaries[1]:
                column = "result"

            elif center < boundaries[2]:
                column = "unit"

            else:
                column = "reference_range"

            cells[column].append(word)

        # Join words within each column.
        row = {
            column: " ".join(
                item["text"].strip()
                for item in cells[column]
            ).strip()
            for column in columns
        }

        # Skip lines that do not contain a test name and result.
        if not row["test_name"] or not row["result"]:
            continue

        # Calculate the minimum confidence across the row.
        all_confidences = []

        for cell_words in cells.values():

            for word in cell_words:

                try:
                    confidence = float(word["confidence"])

                    if confidence >= 0:
                        all_confidences.append(confidence)

                except (ValueError, TypeError, KeyError):
                    continue

        minimum_confidence = (
            min(all_confidences)
            if all_confidences
            else None
        )

        # Manual review if confidence is low or data is missing.
        manual_review_required = (
            minimum_confidence is None
            or minimum_confidence < confidence_threshold
            or not row["unit"]
            or not row["reference_range"]
        )

        rows.append({
            "test_name": row["test_name"],
            "result": row["result"],
            "unit": row["unit"] or None,
            "reference_range": row["reference_range"] or None,
            "source_page": page_number,
            "extraction_confidence": (
                round(minimum_confidence, 2)
                if minimum_confidence is not None
                else None
            ),
            "manual_review_required": manual_review_required
        })

    if not rows:
        return []

    return [
        {
            "table_type": "medical_lab_results",
            "columns": columns,
            "source_page": page_number,
            "rows": rows
        }
    ]