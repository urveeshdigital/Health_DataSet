from PIL import Image, ImageDraw, ImageFont

image = Image.new("RGB", (1800, 2400), "white")
draw = ImageDraw.Draw(image)

font = ImageFont.truetype(
    r"C:\Windows\Fonts\arial.ttf", 30
)

lines = [
    "MEDICAL LABORATORY REPORT",
    "Patient Name: Rahul Sharma",
    "Patient Age: 45 Years",
    "Gender: Male",
    "Report Date: 25-12-2026",
    "COMPLETE BLOOD COUNT",
    "Hemoglobin: 13.5 g/dL",
    "WBC: 7500 cells/uL",
    "RBC: 4.8 million/uL",
    "Platelets: 250000 cells/uL",
    "DIABETES PROFILE",
    "Blood Glucose: 110 mg/dL",
    "HbA1c: 5.8 percent",
    "LIPID PROFILE",
    "Total Cholesterol: 180 mg/dL",
    "HDL Cholesterol: 45 mg/dL",
    "LDL Cholesterol: 100 mg/dL",
    "Triglycerides: 150 mg/dL",
    "KIDNEY FUNCTION",
    "Creatinine: 1.0 mg/dL",
    "Urea: 30 mg/dL",
    "THYROID PROFILE",
    "TSH: 2.5 mIU/L",
    "Report generated for OCR testing.",
    "All values are synthetic test data."
]

y = 100

for line in lines:
    draw.text((100, y), line, fill="black", font=font)
    y += 85

rotated = image.rotate(90, expand=True)

rotated.save(
    "sample_reports/osd_test_rotated.png",
    dpi=(300, 300)
)

print("Rotated test image created successfully!")
