from PIL import Image
import os

SOURCE = "datasets/custom_frames/batch1"
DEST = "datasets/fixed_batch1"

os.makedirs(DEST, exist_ok=True)

count = 0

for file in os.listdir(SOURCE):

    path = os.path.join(SOURCE, file)

    try:
        img = Image.open(path)

        img = img.convert("RGB")

        # Resize large images
        img.thumbnail((1280, 720))

        new_name = f"frame_{count}.jpg"

        img.save(
            os.path.join(DEST, new_name),
            "JPEG",
            quality=95
        )

        count += 1

    except Exception:
        pass

print("Fixed images:", count)