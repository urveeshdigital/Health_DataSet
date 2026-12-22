
import fitz
import pandas as pd
from pathlib import Path

# Input and output folders
input_folder = Path("report1")
output_folder = Path("output")

output_folder.mkdir(exist_ok=True)

# Find all PDF files
pdf_files = list(input_folder.glob("*.pdf"))

print("Total PDF files found:", len(pdf_files))

all_data = []

# Process each PDF
for pdf_file in pdf_files:

    print(f"\nProcessing: {pdf_file.name}")

    doc = fitz.open(pdf_file)

    for page_number, page in enumerate(doc, start=1):

        text = page.get_text("text")

        all_data.append({
            "Report_Name": pdf_file.name,
            "Page_Number": page_number,
            "Extracted_Text": text
        })

    doc.close()

# Convert extracted data into DataFrame
df = pd.DataFrame(all_data)

# Save as Excel
excel_path = output_folder / "all_reports.xlsx"
df.to_excel(excel_path, index=False)

# Save as CSV
df.to_csv(output_folder / "all_reports.csv", index=False)

print("\nExtraction completed successfully!")
print("Total pages processed:", len(df))
print("Excel saved at:", excel_path)
print("CSV saved at: output/all_reports.csv")
