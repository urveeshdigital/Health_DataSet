from PIL import Image

source = Image.open(
    "sample_reports/osd_test_rotated.png"
).convert("RGB")

# Restore upright orientation
upright = source.rotate(
    -90,
    expand=True,
    fillcolor="white"
)

# Introduce a small 5-degree tilt
tilted = upright.rotate(
    5,
    expand=True,
    fillcolor="white"
)

tilted.save(
    "sample_reports/deskew_test.png",
    dpi=(300, 300)
)

print("Tilted medical test image created successfully!")
