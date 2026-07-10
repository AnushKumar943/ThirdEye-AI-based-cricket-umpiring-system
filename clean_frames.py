from PIL import Image
import os

FOLDER = "datasets/custom_frames"

deleted = 0
checked = 0

for file in os.listdir(FOLDER):

    path = os.path.join(FOLDER, file)

    try:
        img = Image.open(path)
        img.verify()

        checked += 1

    except Exception:

        try:
            os.remove(path)
            deleted += 1
        except:
            pass

print("Checked:", checked)
print("Deleted corrupted:", deleted)