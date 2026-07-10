# utils/camera.py

import cv2
import numpy as np
import time
from utils.video_processor import detect_ball_opencv

def encode_frame(frame):
    ret, buffer = cv2.imencode(".jpg", frame)
    if not ret:
        return None

    frame_bytes = buffer.tobytes()
    return (
        b"--frame\r\n"
        b"Content-Type: image/jpeg\r\n"
        b"Content-Length: " + str(len(frame_bytes)).encode("ascii") + b"\r\n\r\n" +
        frame_bytes +
        b"\r\n"
    )

def fallback_frame(message):
    frame = np.zeros((420, 760, 3), dtype=np.uint8)
    frame[:] = (12, 48, 31)
    cv2.rectangle(frame, (26, 26), (734, 394), (255, 255, 255), 2)
    cv2.putText(frame, "ThirdEye LIVE MODE", (55, 110), cv2.FONT_HERSHEY_SIMPLEX, 1.15, (167, 245, 106), 3)
    cv2.putText(frame, message, (55, 185), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (255, 255, 255), 2)
    cv2.putText(frame, "Check webcam permission or connect a camera.", (55, 235), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (220, 235, 225), 2)
    cv2.putText(frame, "Then refresh this page.", (55, 280), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (220, 235, 225), 2)
    return frame

def generate_camera_frames():
    camera = cv2.VideoCapture(0, cv2.CAP_DSHOW)

    if not camera.isOpened():
        while True:
            payload = encode_frame(fallback_frame("Camera could not be opened."))
            if payload:
                yield payload
            time.sleep(1)

    try:
        while True:
            success, frame = camera.read()

            if not success:
                payload = encode_frame(fallback_frame("Camera frame is not available."))
                if payload:
                    yield payload
                time.sleep(1)
                continue

            ball = detect_ball_opencv(frame)

            if ball:
                x, y, r = ball

                cv2.circle(frame, (x, y), r, (0, 255, 255), 3)

                cv2.putText(
                    frame,
                    "Live Ball Detection",
                    (x + 10, y - 10),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 255),
                    2
                )

            cv2.putText(
                frame,
                "ThirdEye LIVE MODE",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 170),
                2
            )

            payload = encode_frame(frame)
            if payload:
                yield payload

    finally:
        camera.release()
