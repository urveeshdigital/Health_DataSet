from PIL import Image, ImageDraw, ImageFont

width, height = 1800, 1100

image = Image.new("RGB", (width, height), "white")
draw = ImageDraw.Draw(image)

font = ImageFont.truetype(
    r"C:\Windows\Fonts\arial.ttf", 30
)

bold = ImageFont.truetype(
    r"C:\Windows\Fonts\arialbd.ttf", 34
)

title_font = ImageFont.truetype(
    r"C:\Windows\Fonts\arialbd.ttf", 42
)

draw.text(
    (100, 50),
    "MEDICAL LABORATORY REPORT",
    fill="black",
    font=title_font
)

draw.text(
    (100, 120),
    "Patient Age: 45",
    fill="black",
    font=font
)

headers = ["TEST NAME", "RESULT", "UNIT", "REFERENCE RANGE"]

rows = [
    ["Hemoglobin", "13.5", "g/dL", "12.0 - 16.0"],
    ["WBC", "7500", "cells/uL", "4000 - 11000"],
    ["RBC", "4.8", "million/uL", "4.0 - 5.5"],
    ["Platelets", "250000", "cells/uL", "150000 - 450000"],
    ["Glucose", "110", "mg/dL", "70 - 100"],
    ["Creatinine", "1.0", "mg/dL", "0.6 - 1.2"]
]

x_positions = [100, 650, 950, 1200]
row_height = 105
start_y = 230

# Draw header and data rows
for row_index, row in enumerate([headers] + rows):

    y = start_y + row_index * row_height

    draw.rectangle(
        (80, y, 1700, y + row_height),
        outline="black",
        width=3
    )

    for column_index, value in enumerate(row):

        x = x_positions[column_index]

        draw.text(
            (x, y + 30),
            value,
            fill="black",
            font=bold if row_index == 0 else font
        )

    # Draw vertical column separators
    for x in [600, 900, 1150]:
        draw.line(
            (x, y, x, y + row_height),
            fill="black",
            width=2
        )

image.save(
    "sample_reports/medical_table_test.png"
)

print("Medical table test image created successfully!")
