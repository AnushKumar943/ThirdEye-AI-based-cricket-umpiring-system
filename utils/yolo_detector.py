import os

_MODEL_CACHE = {}

class YOLODetector:
    """
    YOLO detector wrapper.

    Put your trained model here:
        models/best.pt

    Classes used by datasets2:
        ball
        bat
        batsman

    If model is missing, app will automatically use OpenCV fallback.
    """

    def __init__(self, model_path="models/best.pt", conf=0.25, imgsz=416):
        self.model_path = model_path
        self.conf = conf
        self.imgsz = imgsz
        self.model = None
        self.available = False

        if os.path.exists(model_path):
            try:
                if model_path not in _MODEL_CACHE:
                    from ultralytics import YOLO
                    _MODEL_CACHE[model_path] = YOLO(model_path)
                self.model = _MODEL_CACHE[model_path]
                self.available = True
            except Exception as e:
                print("YOLO loading failed:", e)
                self.available = False

    def detect_ball(self, frame):
        objects = self.detect_objects(frame)
        best_ball = None
        best_conf = 0

        for obj in objects:
            if "ball" not in obj["class_name"]:
                continue

            if obj["confidence"] > best_conf:
                best_conf = obj["confidence"]
                best_ball = (
                    obj["cx"],
                    obj["cy"],
                    max(obj["radius"], 4),
                    round(obj["confidence"], 2)
                )

        return best_ball

    def detect_objects(self, frame):
        if not self.available:
            return []

        try:
            results = self.model.predict(
                frame,
                conf=self.conf,
                imgsz=self.imgsz,
                verbose=False
            )
            objects = []

            for r in results:
                if r.boxes is None:
                    continue

                names = r.names

                for box in r.boxes:
                    cls_id = int(box.cls[0])
                    cls_name = names.get(cls_id, "").lower()
                    confidence = float(box.conf[0])

                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    cx = int((x1 + x2) / 2)
                    cy = int((y1 + y2) / 2)
                    radius = int(max(x2 - x1, y2 - y1) / 2)

                    objects.append({
                        "class_id": cls_id,
                        "class_name": cls_name,
                        "confidence": confidence,
                        "x1": int(x1),
                        "y1": int(y1),
                        "x2": int(x2),
                        "y2": int(y2),
                        "cx": cx,
                        "cy": cy,
                        "radius": radius,
                    })

            return objects

        except Exception as e:
            print("YOLO detection failed:", e)
            return []
