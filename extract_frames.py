import cv2
import os

VIDEO_FOLDER = "videos"
OUTPUT_FOLDER = "datasets/custom_frames"

os.makedirs(OUTPUT_FOLDER, exist_ok=True)

frame_skip = 10

count = 0

for video_name in os.listdir(VIDEO_FOLDER):

    if not video_name.endswith((".mp4", ".avi", ".mov")):
        continue

    video_path = os.path.join(VIDEO_FOLDER, video_name)

    cap = cv2.VideoCapture(video_path)

    frame_id = 0

    while True:

        ret, frame = cap.read()

        if not ret:
            break

        if frame_id % frame_skip == 0:

            filename = f"{video_name}_{count}.jpg"

            cv2.imwrite(
                os.path.join(OUTPUT_FOLDER, filename),
                frame
            )

            count += 1

        frame_id += 1

    cap.release()

print("Frames extracted:", count)