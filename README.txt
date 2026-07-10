ThirdEye - AI Based Cricket Umpiring and Practice Analyzer

Phase 2 Upgrade Added:
1. YOLO model support
2. OpenCV fallback if YOLO model is missing
3. train_yolo.py for custom cricket model training
4. Dataset guide
5. Detector name shown in result page

Current Features:
1. Recorded video upload
2. Ball tracking
3. Pitch heatmap generation
4. Basic LBW simulation
5. Basic boundary distance estimation
6. Flask web interface
7. YOLO model path: models/best.pt

How to run:

1. Open this folder in VS Code

2. Create virtual environment:
   python -m venv venv

3. Activate venv:
   Windows:
   venv\Scripts\activate

4. Install requirements:
   pip install -r requirements.txt

5. Run:
   python app.py

6. Open browser:
   http://127.0.0.1:5000

YOLO training:

1. Download dataset in YOLOv8 format.
2. Place it in:
   datasets/cricket_yolo/

3. Run:
   python train_yolo.py

4. Copy trained model:
   runs/detect/thirdeye_cricket_model/weights/best.pt

5. Paste it into:
   models/best.pt

6. Run again:
   python app.py

Important:
This project is for AI-assisted cricket practice analysis.
It is not official Hawk-Eye or real Hotspot.
