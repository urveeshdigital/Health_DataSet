
import pytesseract
from PIL import Image

# Tesseract installation path
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

# Load image
img = Image.open("report1/notepad1.png")

# Extract text
text = pytesseract.image_to_string(img)

# Display extracted text
print("----- OCR RESULT -----")
print(text)
