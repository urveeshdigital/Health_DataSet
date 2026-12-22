
import fitz
import pandas as pd
import re
from pathlib import Path

input_folder = Path("report1")
output_folder = Path("output")
output_folder.mkdir(exist_ok=True)

all_records = []

for pdf_file in input_folder.glob("*.pdf"):

    print("Processing:", pdf_file.name)

    doc = fitz.open(pdf_file)

    # Extract complete report text
    text = ""

    for page in doc:
        text += page.get_text("text") + "\n"

    doc.close()

    # Extract individual fields
    record = {
        "Report_Name": pdf_file.name,
        "Patient_Name": "",
        "Age": "",
        "Gender": "",
        "Hemoglobin": "",
        "WBC": "",
        "Platelets": "",
        "Salmonella_AH": "",
        "Salmonella_BH": ""
    }

    # Patient name (example pattern)
    match = re.search(
        r"Patient Name\s*[:\-]?\s*(.+)",
        text,
        re.IGNORECASE
    )

    if match:
        record["Patient_Name"] = match.group(1).strip()

    # Age
    match = re.search(
        r"Age\s*[:\-]?\s*(\d+)",
        text,
        re.IGNORECASE
    )

    if match:
        record["Age"] = match.group(1)

    # Gender
    match = re.search(
        r"\b(Male|Female)\b",
        text,
        re.IGNORECASE
    )

    if match:
        record["Gender"] = match.group(1)

    # Widal test results
    patterns = {
        "Salmonella_AH": r"Salmonella paratyphi A,\s*H\s*\(AH\)\s*[\r\n]+([\d:]+)",
        "Salmonella_BH": r"Salmonella paratyphi B,\s*H\s*\(BH\)\s*[\r\n]+([\d:]+)"
    }

    for column, pattern in patterns.items():
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            record[column] = match.group(1)

    all_records.append(record)

# Convert to Excel
df = pd.DataFrame(all_records)

df.to_excel(
    output_folder / "column_wise_reports.xlsx",
    index=False
)

print("\nColumn-wise Excel created successfully!")
print(df)
