import pymupdf
from pathlib import Path

output = Path("sample_reports/multipage_ocr_test.pdf")
image_path = Path("sample_reports/image_test.png")

doc = pymupdf.open()

# Page 1: Digital text
page1 = doc.new_page()
page1.insert_textbox(
    pymupdf.Rect(50, 50, 550, 400),
    """MEDICAL LABORATORY REPORT
Patient Age: 45
Hemoglobin: 13.5 g/dL
Blood Pressure: 120/80
Heart Rate: 75 bpm
This is page one digital text testing.""",
    fontsize=14
)

# Page 2: Scanned image
page2 = doc.new_page()
page2.insert_image(
    page2.rect,
    filename=str(image_path)
)

doc.save(str(output))
doc.close()

print("Two-page mixed PDF created successfully!")
