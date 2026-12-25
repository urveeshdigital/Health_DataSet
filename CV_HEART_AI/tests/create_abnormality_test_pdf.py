import fitz

doc = fitz.open()
page = doc.new_page()

report_text = """
MEDICAL LABORATORY REPORT

Patient Age: 45

Hemoglobin: 10.0 g/dL (12 - 16)

Total Cholesterol: 220 mg/dL (100 - 200)

Glucose: 90 mg/dL
"""

page.insert_textbox(
    fitz.Rect(50, 50, 545, 300),
    report_text,
    fontsize=12
)

doc.save("sample_reports/abnormality_test.pdf")
doc.close()

print("Abnormality test PDF created!")
