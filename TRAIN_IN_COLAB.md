# Train ThirdEye YOLO On Google Colab GPU

Use this when local CPU training is too slow.

## 1. Upload Project Data

Upload these to Google Drive:

- `datasets2/`
- `yolov8n.pt`

Recommended Drive layout:

```text
MyDrive/ThirdEyeTraining/
  datasets2/
    thirdeye_data.yaml
    train/images
    train/labels
    valid/images
    valid/labels
    test/images
    test/labels
  yolov8n.pt
```

## 2. Colab Runtime

In Colab:

```text
Runtime -> Change runtime type -> GPU
```

## 3. Run This In Colab

```python
!pip install -q ultralytics

from google.colab import drive
drive.mount('/content/drive')

from pathlib import Path
from ultralytics import YOLO
import shutil

ROOT = Path('/content/drive/MyDrive/ThirdEyeTraining')
DATA = ROOT / 'datasets2' / 'thirdeye_data.yaml'
BASE = ROOT / 'yolov8n.pt'

model = YOLO(str(BASE))

results = model.train(
    data=str(DATA),
    epochs=20,
    imgsz=640,
    batch=16,
    device=0,
    workers=2,
    project=str(ROOT / 'runs'),
    name='thirdeye_datasets2_gpu',
    exist_ok=True,
)

model.val(data=str(DATA), split='test', device=0)

best = Path(results.save_dir) / 'weights' / 'best.pt'
target = ROOT / 'best_gpu.pt'
shutil.copy2(best, target)
print(f'Trained model saved to: {target}')
```

## 4. Bring Model Back To App

Download `best_gpu.pt` from Drive, then copy it into this project as:

```text
models/best.pt
```

Restart Flask after replacing the model.

## Time Notes

For today by 5 PM, use `epochs=10` or `epochs=20`.

Use `epochs=50` only if you can leave Colab running longer.
