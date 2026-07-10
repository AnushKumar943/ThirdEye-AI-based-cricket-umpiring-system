import os
import shutil
from PIL import Image

SOURCE = "datasets/custom_frames/batch1"
OUTPUT = "datasets/roboflow_upload_batches"
BATCH_SIZE = 10

os.makedirs(OUTPUT, exist_ok=True)

files = [
    f for f in os.listdir(SOURCE)
    if f.lower().endswith((".jpg", ".jpeg", ".png"))
]

batch_no = 1
count = 0

for i, file in enumerate(files):
    batch_folder = os.path.join(OUTPUT, f"batch_{batch_no}")
    os.makedirs(batch_folder, exist_ok=True)

    src = os.path.join(SOURCE, file)

    try:
        img = Image.open(src).convert("RGB")
        img.thumbnail((1280, 720))

        new_name = f"frame_{i}.jpg"
        img.save(os.path.join(batch_folder, new_name), "JPEG", quality=95)

        count += 1

        if count % BATCH_SIZE == 0:
            batch_no += 1

    except Exception:
        pass

print("Created batches:", batch_no)
print("Total images fixed:", count)