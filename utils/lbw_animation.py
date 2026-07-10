# utils/lbw_animation.py

import os
from datetime import datetime

import cv2
import numpy as np

from utils.pitch_zones import PITCH_ZONES

OUTPUT_FOLDER = "static/outputs"


def _draw_text(frame, text, origin, scale, color, thickness=2):
    x, y = origin
    cv2.putText(frame, text, (x + 2, y + 2), cv2.FONT_HERSHEY_SIMPLEX, scale, (10, 24, 16), thickness + 1, cv2.LINE_AA)
    cv2.putText(frame, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, thickness, cv2.LINE_AA)


def _pitch_edges(y, width, height):
    top_y = int(height * 0.15)
    bottom_y = int(height * 0.91)
    ratio = np.clip((y - top_y) / max(1, bottom_y - top_y), 0, 1)
    top_half = width * 0.075
    bottom_half = width * 0.24
    half_width = top_half + ratio * (bottom_half - top_half)
    center = width // 2
    return int(center - half_width), int(center + half_width)


def _map_point(point, source_width, source_height, width, height):
    x, y = point
    top_y = int(height * 0.15)
    bottom_y = int(height * 0.91)
    map_y = top_y + np.clip(y / max(source_height, 1), 0, 1) * (bottom_y - top_y)
    left, right = _pitch_edges(map_y, width, height)
    source_x = np.clip(x / max(source_width, 1), 0.18, 0.82)
    centered = (source_x - 0.5) / 0.32
    map_x = np.clip(width // 2 + centered * (right - left) * 0.36, left + 10, right - 10)
    return np.array([map_x, map_y], dtype=float)


def _median_point(points):
    if not points:
        return None
    array = np.array(points, dtype=float)
    return tuple(np.median(array, axis=0))


def _clean_lbw_path(points, predicted_path, source_width, source_height, width, height):
    top_release = (source_width // 2, int(source_height * 0.08))
    wicket_target = (source_width // 2, int(source_height * 0.88))
    valid = sorted(
        [
            (float(x), float(y))
            for x, y in (points or [])
            if source_height * 0.05 <= y <= source_height * 0.96
        ],
        key=lambda item: item[1],
    )

    if len(valid) >= 3:
        pitching = _median_point(valid[:max(2, len(valid) // 3)])
        impact = _median_point(valid[-max(2, len(valid) // 3):])
    elif valid:
        pitching = valid[0]
        impact = valid[-1]
    else:
        pitching = (source_width // 2, int(source_height * 0.42))
        impact = (source_width // 2, int(source_height * 0.68))

    predicted_valid = [
        (float(x), float(y))
        for x, y in (predicted_path or [])
        if -source_height * 0.1 <= y <= source_height * 1.1
    ]
    if predicted_valid:
        wicket_target = predicted_valid[-1]

    release_mapped = _map_point(top_release, source_width, source_height, width, height)
    pitch_mapped = _map_point(pitching, source_width, source_height, width, height)
    impact_mapped = _map_point(impact, source_width, source_height, width, height)
    wicket_mapped = _map_point(wicket_target, source_width, source_height, width, height)

    top_y = int(height * 0.15)
    bottom_y = int(height * 0.91)
    pitch_mapped[1] = np.clip(pitch_mapped[1], top_y + int((bottom_y - top_y) * 0.34), bottom_y - 112)
    impact_mapped[1] = max(pitch_mapped[1] + 95, min(impact_mapped[1], bottom_y - 62))
    wicket_mapped[1] = bottom_y - 18

    line_x = np.median([release_mapped[0], pitch_mapped[0], impact_mapped[0], wicket_mapped[0]])
    release_mapped[0] = line_x - 8
    pitch_mapped[0] = line_x
    impact_mapped[0] = line_x + 8
    wicket_mapped[0] = line_x + 15

    actual_path = _sample_polyline([release_mapped, pitch_mapped, impact_mapped], 36)
    predicted_line = _sample_polyline([impact_mapped, wicket_mapped], 24)
    return actual_path, predicted_line


def _sample_polyline(points, count):
    if len(points) < 2:
        return points
    segments = []
    lengths = []
    for start, end in zip(points[:-1], points[1:]):
        length = float(np.linalg.norm(end - start))
        segments.append((start, end, length))
        lengths.append(length)
    total = max(sum(lengths), 1)
    samples = []
    for index in range(count):
        target = total * index / max(1, count - 1)
        walked = 0
        for start, end, length in segments:
            if walked + length >= target or (start is segments[-1][0] and end is segments[-1][1]):
                t = 0 if length == 0 else np.clip((target - walked) / length, 0, 1)
                samples.append(start + t * (end - start))
                break
            walked += length
    return samples


def _status_color(value):
    text = str(value or "").lower()
    if "out" in text and "not" not in text:
        return (48, 48, 220)
    if "hitting" in text or "line" in text:
        return (70, 190, 80)
    if "umpire" in text or "not clear" in text:
        return (58, 166, 225)
    return (48, 48, 220)


def _draw_ground(frame):
    height, width = frame.shape[:2]
    frame[:] = (31, 105, 48)
    for stripe in range(0, width, 72):
        color = (37, 119, 55) if (stripe // 72) % 2 == 0 else (28, 96, 46)
        cv2.rectangle(frame, (stripe, 0), (stripe + 72, height), color, -1)

    top_y = int(height * 0.15)
    bottom_y = int(height * 0.91)
    top_left, top_right = _pitch_edges(top_y, width, height)
    bottom_left, bottom_right = _pitch_edges(bottom_y, width, height)
    pitch_poly = np.array([[top_left, top_y], [top_right, top_y], [bottom_right, bottom_y], [bottom_left, bottom_y]], dtype=np.int32)
    cv2.fillPoly(frame, [pitch_poly], (194, 181, 137))
    cv2.polylines(frame, [pitch_poly], True, (244, 238, 204), 3, cv2.LINE_AA)

    for zone in PITCH_ZONES:
        y1 = int(top_y + zone["min_ratio"] * (bottom_y - top_y))
        y2 = int(top_y + zone["max_ratio"] * (bottom_y - top_y))
        if y2 - y1 < 26:
            continue
        left, right = _pitch_edges((y1 + y2) // 2, width, height)
        cv2.line(frame, (left - 18, y1), (right + 18, y1), (255, 250, 220), 1, cv2.LINE_AA)
        if zone["map_label"] in {"Short", "Good", "Full", "Yorker / Slot"}:
            _draw_text(frame, zone["map_label"].upper(), (right + 42, (y1 + y2) // 2 + 5), 0.46, (255, 255, 255), 1)

    for wicket_y, direction in ((top_y + 26, 1), (bottom_y - 28, -1)):
        left, right = _pitch_edges(wicket_y, width, height)
        center_x = (left + right) // 2
        for offset in (-12, 0, 12):
            cv2.line(frame, (center_x + offset, wicket_y), (center_x + offset, wicket_y + direction * 56), (42, 42, 205), 8, cv2.LINE_AA)
            cv2.line(frame, (center_x + offset, wicket_y), (center_x + offset, wicket_y + direction * 56), (235, 238, 236), 2, cv2.LINE_AA)
        cv2.line(frame, (center_x - 28, wicket_y + direction * 8), (center_x + 28, wicket_y + direction * 8), (42, 42, 205), 5, cv2.LINE_AA)


def create_lbw_broadcast_animation(points, predicted_path, source_width, source_height, lbw_result, output_name=None):
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    width, height = 960, 540
    fps = 24
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_name = output_name or f"lbw_broadcast_animation_{timestamp}.webm"
    output_path = os.path.join(OUTPUT_FOLDER, output_name)

    actual_path, predicted_line = _clean_lbw_path(points, predicted_path, source_width, source_height, width, height)
    mapped_path = actual_path + predicted_line[1:]
    actual_count = len(actual_path)
    total_frames = max(96, len(mapped_path) * 4)
    writer = cv2.VideoWriter(output_path, cv2.VideoWriter_fourcc(*"VP80"), fps, (width, height))
    if not writer.isOpened():
        return None

    wicket_y = int(height * 0.91) - 28
    wicket_left, wicket_right = _pitch_edges(wicket_y, width, height)
    wicket_center = (wicket_left + wicket_right) // 2
    wicket_box = (
        wicket_center - 42,
        wicket_y - 70,
        wicket_center + 42,
        wicket_y + 8,
    )

    panels = [
        ("PITCHING", lbw_result.get("pitching", "-")),
        ("IMPACT", lbw_result.get("impact", "-")),
        ("WICKET", lbw_result.get("wicket", "-")),
        ("DECISION", lbw_result.get("decision", "-")),
    ]

    for frame_no in range(total_frames):
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        _draw_ground(frame)

        progress = min(1.0, frame_no / max(1, total_frames - 22))
        visible_count = max(2, min(len(mapped_path), int(progress * len(mapped_path)) + 1))
        visible = mapped_path[:visible_count]

        for i in range(1, len(visible)):
            is_predicted = i >= actual_count
            color = (38, 54, 238) if is_predicted else (0, 242, 255)
            cv2.line(frame, tuple(visible[i - 1].astype(int)), tuple(visible[i].astype(int)), color, 4, cv2.LINE_AA)

        ball_pos = visible[-1]
        arc = 44 * np.sin(np.pi * progress)
        ball = (int(ball_pos[0]), int(ball_pos[1] - arc))
        cv2.circle(frame, ball, 13, (0, 242, 255), -1, cv2.LINE_AA)
        cv2.circle(frame, ball, 20, (0, 242, 255), 2, cv2.LINE_AA)

        box_color = _status_color(lbw_result.get("wicket"))
        cv2.rectangle(frame, (wicket_box[0], wicket_box[1]), (wicket_box[2], wicket_box[3]), box_color, 4, cv2.LINE_AA)
        _draw_text(frame, "WICKET LINE BOX", (wicket_box[0] - 28, wicket_box[1] - 12), 0.48, (255, 255, 255), 1)

        if visible_count > actual_count:
            for predicted_point in visible[actual_count:]:
                cv2.circle(frame, tuple(predicted_point.astype(int)), 5, (38, 54, 238), -1, cv2.LINE_AA)

        _draw_text(frame, "THIRDEYE LBW TRACKING", (34, 48), 0.72, (255, 255, 255), 2)
        decision = str(lbw_result.get("decision", "-")).upper()
        decision_color = (48, 48, 220) if decision == "OUT" else (70, 190, 80)
        cv2.rectangle(frame, (34, 66), (250, 118), decision_color, -1)
        _draw_text(frame, f"DECISION: {decision}", (50, 101), 0.68, (255, 255, 255), 2)

        panel_x = width - 316
        for index, (label, value) in enumerate(panels):
            y = 44 + index * 86
            color = _status_color(value)
            cv2.rectangle(frame, (panel_x, y), (width - 34, y + 66), (6, 42, 22), -1)
            cv2.rectangle(frame, (panel_x, y), (width - 34, y + 66), color, 3)
            _draw_text(frame, label, (panel_x + 18, y + 25), 0.52, (198, 255, 145), 1)
            _draw_text(frame, str(value).upper(), (panel_x + 18, y + 54), 0.55, (255, 255, 255), 2)

        _draw_text(frame, "ACTUAL PATH", (44, height - 70), 0.52, (0, 242, 255), 2)
        _draw_text(frame, "PREDICTED PATH", (44, height - 38), 0.52, (80, 94, 255), 2)
        writer.write(frame)

    writer.release()
    return output_path
