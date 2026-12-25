
import unittest

from reference_range import (
    extract_reference_ranges,
    detect_abnormality,
    analyze_parameter
)


class TestReferenceRange(unittest.TestCase):

    def test_normal_value(self):
        result = detect_abnormality(
            14,
            {"low": 12, "high": 16}
        )
        self.assertEqual(result, "NORMAL")

    def test_low_value(self):
        result = detect_abnormality(
            10,
            {"low": 12, "high": 16}
        )
        self.assertEqual(result, "LOW")

    def test_high_value(self):
        result = detect_abnormality(
            18,
            {"low": 12, "high": 16}
        )
        self.assertEqual(result, "HIGH")

    def test_missing_range(self):
        result = detect_abnormality(14, None)
        self.assertEqual(result, "UNKNOWN")

    def test_missing_value(self):
        result = detect_abnormality(
            None,
            {"low": 12, "high": 16}
        )
        self.assertEqual(result, "UNKNOWN")

    def test_extract_reference_range(self):
        text = "Hemoglobin: 13.5 g/dL 12 - 16"
        result = extract_reference_ranges(text)

        self.assertTrue(len(result) > 0)

    def test_analyze_parameter(self):
        result = analyze_parameter(
            14,
            {"low": 12, "high": 16}
        )

        self.assertEqual(
            result["abnormality_indicator"],
            "NORMAL"
        )


if __name__ == "__main__":
    unittest.main()
