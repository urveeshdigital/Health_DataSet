from PIL import Image, ImageFilter
import numpy as np

source = Image.open(
    "sample_reports/image_test.png"
).convert("RGB")

# Blurred image
blurred = source.filter(
    ImageFilter.GaussianBlur(radius=1.5)
)

blurred.save(
    "sample_reports/blurred_test.png"
)

# Noisy image
array = np.array(source).astype(np.float32)

rng = np.random.default_rng(42)
noise = rng.normal(0, 12, array.shape)

noisy_array = np.clip(
    array + noise, 0, 255
).astype(np.uint8)

Image.fromarray(noisy_array).save(
    "sample_reports/noisy_test.png"
)

print("Blurred and noisy test images created!")
