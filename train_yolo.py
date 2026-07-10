import torch
from ultralytics import YOLO
from pathlib import Path
import os
import shutil


DATA_YAML = "datasets2/thirdeye_data.yaml"
BASE_MODEL = "yolov8n.pt"
RUN_NAME = "thirdeye_datasets2"
MODEL_OUTPUT = Path("models/best.pt")
PROJECT_DIR = Path("runs/detect")
RESUME_CHECKPOINT = PROJECT_DIR / RUN_NAME / "weights" / "last.pt"
LEGACY_RESUME_CHECKPOINT = Path("runs/detect/runs/detect/thirdeye_datasets2/weights/last.pt")


def main():
    resume = os.environ.get("THIRDEYE_RESUME", "0").lower() in {"1", "true", "yes"}
    resume_checkpoint = RESUME_CHECKPOINT
    if resume and not resume_checkpoint.exists() and LEGACY_RESUME_CHECKPOINT.exists():
        resume_checkpoint = LEGACY_RESUME_CHECKPOINT

    model_path = resume_checkpoint if resume and resume_checkpoint.exists() else Path(BASE_MODEL)
    if resume and model_path != resume_checkpoint:
        raise FileNotFoundError(
            f"Resume checkpoint not found: {RESUME_CHECKPOINT} or {LEGACY_RESUME_CHECKPOINT}"
        )

    model = YOLO(str(model_path))
    epochs = int(os.environ.get("THIRDEYE_EPOCHS", "50"))
    batch = int(os.environ.get("THIRDEYE_BATCH", "4"))
    imgsz = int(os.environ.get("THIRDEYE_IMGSZ", "640"))
    device = os.environ.get("THIRDEYE_DEVICE")
    if device is None:
        device = "0" if torch.cuda.is_available() else "cpu"

    train_kwargs = {
        "data": DATA_YAML,
        "epochs": epochs,
        "imgsz": imgsz,
        "batch": batch,
        "workers": 0,
        "device": device,
        "project": str(PROJECT_DIR),
        "name": RUN_NAME,
        "exist_ok": True,
    }
    if resume:
        train_kwargs["resume"] = True

    results = model.train(**train_kwargs)

    metrics = model.val(data=DATA_YAML, split="test")
    print(metrics)

    trained_model = Path(results.save_dir) / "weights" / "best.pt"

    if not trained_model.exists():
        raise FileNotFoundError(f"Trained model not found: {trained_model}")

    MODEL_OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    if MODEL_OUTPUT.exists():
        backup_path = MODEL_OUTPUT.with_name("best_previous.pt")
        shutil.copy2(MODEL_OUTPUT, backup_path)
        print(f"Previous model backed up to {backup_path}")

    shutil.copy2(trained_model, MODEL_OUTPUT)
    print(f"New model copied to {MODEL_OUTPUT}")
    print("Flask app will use this model through utils.video_processor -> YOLODetector.")


if __name__ == "__main__":
    main()
