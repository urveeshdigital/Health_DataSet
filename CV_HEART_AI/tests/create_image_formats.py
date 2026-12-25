from PIL import Image

source = Image.open("sample_reports/image_test.png").convert("RGB")

source.save("sample_reports/image_test.jpg", "JPEG", quality=95)
source.save("sample_reports/image_test.jpeg", "JPEG", quality=95)

print("JPG and JPEG test images created successfully!")
