
import fitz
import os

# PDF file path
pdf_path = "report1/Desh Raj Sharma-Male63 years-29731.pdf"

# Create output folder automatically
os.makedirs("output", exist_ok=True)

# Open PDF
doc = fitz.open(pdf_path)

# Store extracted text
all_text = ""

for page_number, page in enumerate(doc):

    text = page.get_text()

    all_text += f"\n--- PAGE {page_number + 1} ---\n"
    all_text += text

# Display extracted text
print("PDF DATA EXTRACTION")
print(all_text)

# Save extracted text
with open("output/extracted_data.txt", "w", encoding="utf-8") as file:
    file.write(all_text)

print("\nData extracted successfully!")
print("File saved in output/extracted_data.txt")

doc.close()
