# utils/boundary_animation.py

import cv2
import os
import numpy as np
from datetime import datetime

OUTPUT_FOLDER = "static/outputs"

FIELD_DIRECTIONS = [
    ("third man", -157.5, -112.5),
    ("point", -112.5, -67.5),
    ("cover", -67.5, -35),
    ("mid off", -35, -12),
    ("long off", -12, 12),
    ("long on", 12, 35),
    ("mid wicket", 35, 67.5),
    ("square leg", 67.5, 112.5),
    ("fine leg", 112.5, 157.5),
]

def classify_shot_direction(points):
    if len(points) < 2:
        return "long off", 0

    start = np.array(points[0], dtype=float)
    end = np.array(points[-1], dtype=float)
    dx = end[0] - start[0]
    dy = end[1] - start[1]

    if abs(dx) + abs(dy) < 1:
        return "long off", 0

    angle = float(np.degrees(np.arctan2(dx, -dy)))
    for label, low, high in FIELD_DIRECTIONS:
        if low <= angle < high:
            return label, angle
    return "fine leg", angle

def shot_result_label(result_text):
    text = (result_text or "").upper()
    if "SIX" in text:
        return "SIX"
    if "FOUR" in text:
        return "FOUR"
    if "THREE" in text:
        return "THREE"
    if "TWO" in text:
        return "TWO"
    if "SINGLE" in text:
        return "ONE"
    return "DOT"

def direction_endpoint(angle, center, x_radius, y_radius, multiplier=0.82):
    radians = np.radians(angle)
    x = center[0] + np.sin(radians) * x_radius * multiplier
    y = center[1] - np.cos(radians) * y_radius * multiplier
    return np.array([x, y], dtype=float)

def draw_text_with_shadow(frame, text, origin, scale, color, thickness=2):
    x, y = origin
    cv2.putText(frame, text, (x + 2, y + 2), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 22, 12), thickness + 1, cv2.LINE_AA)
    cv2.putText(frame, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, thickness, cv2.LINE_AA)

def create_boundary_animation(points, ground_size, result_text, estimated_distance=None):
    if len(points) < 2:
        return None

    width, height = 960, 540
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_name = f"boundary_animation_{timestamp}.webm"
    output_path = os.path.join(OUTPUT_FOLDER, output_name)

    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    fourcc = cv2.VideoWriter_fourcc(*"VP80")
    writer = cv2.VideoWriter(output_path, fourcc, 24, (width, height))

    direction, angle = classify_shot_direction(points)
    result_label = shot_result_label(result_text)
    display_distance = estimated_distance if estimated_distance is not None else ground_size
    center = np.array([width // 2, height // 2 + 12], dtype=float)
    boundary_x_radius = 390
    boundary_y_radius = 218
    pitch_start = np.array([width // 2, height // 2 + 92], dtype=float)
    shot_multiplier = 1.22 if result_label == "SIX" else 1.02 if result_label == "FOUR" else 0.68 if result_label in {"THREE", "TWO"} else 0.42
    end = direction_endpoint(angle, center, boundary_x_radius, boundary_y_radius, shot_multiplier)
    frames = 118

    for i in range(frames):
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        frame[:] = (21, 93, 45)

        # Grass stripes and boundary rope.
        for stripe in range(0, width, 64):
            color = (27, 108, 52) if (stripe // 64) % 2 == 0 else (24, 98, 48)
            cv2.rectangle(frame, (stripe, 0), (stripe + 64, height), color, -1)

        cv2.ellipse(frame, tuple(center.astype(int)), (boundary_x_radius, boundary_y_radius), 0, 0, 360, (232, 245, 229), 5)
        cv2.ellipse(frame, tuple(center.astype(int)), (308, 172), 0, 0, 360, (45, 132, 62), 2)

        # Pitch, crease and stumps.
        pitch_top = int(center[1] - 110)
        pitch_bottom = int(center[1] + 118)
        cv2.rectangle(frame, (width // 2 - 42, pitch_top), (width // 2 + 42, pitch_bottom), (188, 172, 121), -1)
        cv2.rectangle(frame, (width // 2 - 42, pitch_top), (width // 2 + 42, pitch_bottom), (236, 229, 193), 2)
        cv2.line(frame, (width // 2 - 58, pitch_bottom - 24), (width // 2 + 58, pitch_bottom - 24), (255, 250, 220), 2)
        cv2.line(frame, (width // 2 - 58, pitch_top + 24), (width // 2 + 58, pitch_top + 24), (255, 250, 220), 2)
        for offset in (-8, 0, 8):
            cv2.line(frame, (width // 2 + offset, pitch_bottom - 42), (width // 2 + offset, pitch_bottom - 16), (255, 255, 255), 3)

        labels = {
            "long off": (width // 2 + 28, 63),
            "mid off": (width // 2 - 174, 112),
            "cover": (width // 2 - 318, 176),
            "point": (width // 2 - 346, 292),
            "third man": (width // 2 - 272, 402),
            "long on": (width // 2 + 125, 104),
            "mid wicket": (width // 2 + 238, 190),
            "square leg": (width // 2 + 270, 304),
            "fine leg": (width // 2 + 208, 410),
        }
        for label, pos in labels.items():
            label_color = (198, 255, 145) if label == direction else (215, 238, 217)
            draw_text_with_shadow(frame, label.upper(), pos, 0.48, label_color, 1)

        t = min(1.0, i / (frames - 28))
        eased = 1 - (1 - t) ** 3
        pos = pitch_start + eased * (end - pitch_start)
        arc_height = 122 * np.sin(np.pi * eased)
        ball_x = int(pos[0])
        ball_y = int(pos[1] - arc_height)

        trail_steps = 28
        previous = None
        for step in range(max(1, int(eased * trail_steps))):
            step_t = step / max(1, trail_steps - 1)
            if step_t > eased:
                break
            step_pos = pitch_start + step_t * (end - pitch_start)
            step_arc = 122 * np.sin(np.pi * step_t)
            current = (int(step_pos[0]), int(step_pos[1] - step_arc))
            if previous is not None:
                cv2.line(frame, previous, current, (26, 245, 211), 4, cv2.LINE_AA)
            previous = current

        cv2.arrowedLine(frame, tuple(pitch_start.astype(int)), tuple(end.astype(int)), (167, 245, 106), 2, cv2.LINE_AA, tipLength=0.03)
        cv2.circle(frame, (ball_x, ball_y), 12, (0, 242, 255), -1, cv2.LINE_AA)
        cv2.circle(frame, (ball_x, ball_y), 19, (0, 242, 255), 2, cv2.LINE_AA)

        distance_now = display_distance * eased
        info_panel = np.array([[34, 34], [368, 34], [368, 148], [34, 148]], dtype=np.int32)
        cv2.fillPoly(frame, [info_panel], (4, 36, 20))
        cv2.polylines(frame, [info_panel], True, (167, 245, 106), 2)
        draw_text_with_shadow(frame, "THIRDEYE BOUNDARY TRAVEL", (54, 67), 0.62, (255, 255, 255), 2)
        draw_text_with_shadow(frame, f"DIRECTION: {direction.upper()}", (54, 100), 0.58, (198, 255, 145), 2)
        draw_text_with_shadow(frame, f"DISTANCE: {distance_now:0.1f} m / {display_distance:0.1f} m", (54, 132), 0.54, (255, 255, 255), 2)

        result_panel = np.array([[width - 304, 34], [width - 34, 34], [width - 34, 148], [width - 304, 148]], dtype=np.int32)
        cv2.fillPoly(frame, [result_panel], (7, 50, 26))
        cv2.polylines(frame, [result_panel], True, (255, 255, 255), 2)
        result_color = (0, 242, 255) if result_label in {"SIX", "FOUR"} else (198, 255, 145)
        draw_text_with_shadow(frame, result_label, (width - 246, 86), 1.22, result_color, 3)
        draw_text_with_shadow(frame, f"GROUND: {ground_size:0.0f} m", (width - 274, 124), 0.58, (255, 255, 255), 2)

        if i > frames - 34:
            draw_text_with_shadow(frame, f"{direction.upper()}  |  {display_distance:0.1f} m  |  {result_label}", (width // 2 - 238, height - 42), 0.72, (255, 255, 255), 2)

        writer.write(frame)

    writer.release()
    return output_path
