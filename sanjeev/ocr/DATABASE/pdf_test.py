
import fitz

pdf_path = "report1/Desh Raj Sharma-Male63 years-29731.pdf"

doc = fitz.open(pdf_path)

print("Total Pages:", len(doc))

for page_number, page in enumerate(doc):
    text = page.get_text()

    print(f"\n--- Page {page_number + 1} ---")
    print(text[:1000])
