import cv2
import numpy as np

image_path = "sample_reports/deskew_test.png"

image = cv2.imread(image_path)

if image is None:
    raise FileNotFoundError(image_path)

gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

# Remove minor noise
gray = cv2.GaussianBlur(gray, (5, 5), 0)

# Detect text pixels
_, threshold = cv2.threshold(
    gray,
    0,
    255,
    cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
)

coordinates = cv2.findNonZero(threshold)

if coordinates is None:
    print("No text detected for skew estimation.")
else:
    angle = cv2.minAreaRect(coordinates)[-1]

    if angle < -45:
        correction_angle = -(90 + angle)
    else:
        correction_angle = -angle

    print("Estimated correction angle:", round(correction_angle, 2))
    print("Absolute skew:", round(abs(correction_angle), 2))
