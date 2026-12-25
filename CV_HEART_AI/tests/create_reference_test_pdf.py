import fitz

doc = fitz.open()
page = doc.new_page()

report_text = """
MEDICAL LABORATORY REPORT

Patient Age: 45

Hemoglobin: 13.5 g/dL (12 - 16)

Total Cholesterol: 180 mg/dL (100 - 200)
"""

page.insert_textbox(
    fitz.Rect(50, 50, 545, 300),
    report_text,
    fontsize=12
)

doc.save("sample_reports/reference_range_test.pdf")
doc.close()

print("Test PDF created successfully!")
