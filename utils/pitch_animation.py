# utils/pitch_animation.py

import os
from datetime import datetime

import cv2
import numpy as np

from utils.pitch_zones import PITCH_ZONES, get_pitch_zone_definition

OUTPUT_FOLDER = "static/outputs"


def _hex_to_bgr(hex_color):
    value = hex_color.lstrip("#")
    r = int(value[0:2], 16)
    g = int(value[2:4], 16)
    b = int(value[4:6], 16)
    return b, g, r


def _draw_text(frame, text, origin, scale, color, thickness=2):
    x, y = origin
    cv2.putText(frame, text, (x + 2, y + 2), cv2.FONT_HERSHEY_SIMPLEX, scale, (8, 28, 16), thickness + 1, cv2.LINE_AA)
    cv2.putText(frame, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, thickness, cv2.LINE_AA)


def _pitch_edges(y, width, height):
    top_y = int(height * 0.16)
    bottom_y = int(height * 0.90)
    ratio = np.clip((y - top_y) / max(1, bottom_y - top_y), 0, 1)
    top_half = width * 0.07
    bottom_half = width * 0.23
    half_width = top_half + ratio * (bottom_half - top_half)
    center = width // 2
    return int(center - half_width), int(center + half_width)


def _map_pitch_point(point, source_width, source_height, width, height):
    x, y = point
    top_y = int(height * 0.16)
    bottom_y = int(height * 0.90)
    map_y = top_y + (np.clip(y / max(source_height, 1), 0, 1) * (bottom_y - top_y))
    left, right = _pitch_edges(map_y, width, height)
    source_x = np.clip(x / max(source_width, 1), 0.18, 0.82)
    centered = (source_x - 0.5) / 0.32
    map_x = np.clip(width // 2 + centered * (right - left) * 0.34, left + 10, right - 10)
    return np.array([map_x, map_y], dtype=float)


def _draw_pitch(frame):
    height, width = frame.shape[:2]
    frame[:] = (30, 103, 48)

    for stripe in range(0, width, 72):
        color = (34, 115, 53) if (stripe // 72) % 2 == 0 else (27, 96, 45)
        cv2.rectangle(frame, (stripe, 0), (stripe + 72, height), color, -1)

    top_y = int(height * 0.16)
    bottom_y = int(height * 0.90)
    top_left, top_right = _pitch_edges(top_y, width, height)
    bottom_left, bottom_right = _pitch_edges(bottom_y, width, height)
    pitch_poly = np.array([[top_left, top_y], [top_right, top_y], [bottom_right, bottom_y], [bottom_left, bottom_y]], dtype=np.int32)
    cv2.fillPoly(frame, [pitch_poly], (194, 181, 137))
    cv2.polylines(frame, [pitch_poly], True, (244, 238, 204), 3, cv2.LINE_AA)

    for zone in PITCH_ZONES:
        y1 = int(top_y + zone["min_ratio"] * (bottom_y - top_y))
        y2 = int(top_y + zone["max_ratio"] * (bottom_y - top_y))
        l1, r1 = _pitch_edges(y1, width, height)
        l2, r2 = _pitch_edges(y2, width, height)
        poly = np.array([[l1, y1], [r1, y1], [r2, y2], [l2, y2]], dtype=np.int32)
        overlay = frame.copy()
        cv2.fillPoly(overlay, [poly], _hex_to_bgr(zone["color"]))
        cv2.addWeighted(overlay, 0.54, frame, 0.46, 0, frame)
        label_y = int((y1 + y2) / 2)
        label_x = int((l1 + l2) / 2 + 16)
        _draw_text(frame, zone["map_label"].upper(), (label_x, label_y + 5), 0.48, (255, 255, 255), 1)

    for crease_y in (top_y + 34, bottom_y - 42):
        left, right = _pitch_edges(crease_y, width, height)
        cv2.line(frame, (left - 34, crease_y), (right + 34, crease_y), (255, 250, 220), 3, cv2.LINE_AA)

    for wicket_y, direction in ((top_y + 26, 1), (bottom_y - 26, -1)):
        left, right = _pitch_edges(wicket_y, width, height)
        center_x = (left + right) // 2
        for offset in (-10, 0, 10):
            cv2.line(frame, (center_x + offset, wicket_y), (center_x + offset, wicket_y + direction * 44), (246, 248, 244), 6, cv2.LINE_AA)
        cv2.line(frame, (center_x - 22, wicket_y + direction * 8), (center_x + 22, wicket_y + direction * 8), (220, 40, 36), 3, cv2.LINE_AA)


def create_pitch_animation(points, source_width, source_height, pitch_type, speed=None):
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    if not points:
        points = [(source_width // 2, int(source_height * 0.58))]

    width, height = 960, 540
    fps = 24
    frames_per_delivery = 54
    pause_frames = 16
    max_points = points[:6]
    total_frames = max(80, len(max_points) * (frames_per_delivery + pause_frames))
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = os.path.join(OUTPUT_FOLDER, f"pitch_heatmap_animation_{timestamp}.webm")

    writer = cv2.VideoWriter(output_path, cv2.VideoWriter_fourcc(*"VP80"), fps, (width, height))
    if not writer.isOpened():
        return None

    release = np.array([width // 2, int(height * 0.08)], dtype=float)
    wicket_target = np.array([width // 2, int(height * 0.88)], dtype=float)
    mapped_points = [_map_pitch_point(point, source_width, source_height, width, height) for point in max_points]

    for frame_no in range(total_frames):
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        _draw_pitch(frame)

        delivery_index = min(len(mapped_points) - 1, frame_no // (frames_per_delivery + pause_frames))
        local = frame_no % (frames_per_delivery + pause_frames)
        t = min(1.0, local / max(1, frames_per_delivery - 1))
        pitch_point = mapped_points[delivery_index]
        zone = get_pitch_zone_definition(max_points[delivery_index][1], source_height)
        marker_color = _hex_to_bgr(zone["marker_color"])

        first_leg_end = pitch_point
        second_leg_start = pitch_point
        if t < 0.62:
            leg_t = t / 0.62
            pos = release + leg_t * (first_leg_end - release)
            arc = 76 * np.sin(np.pi * leg_t)
        else:
            leg_t = (t - 0.62) / 0.38
            pos = second_leg_start + leg_t * (wicket_target - second_leg_start)
            arc = 28 * np.sin(np.pi * leg_t)

        ball = (int(pos[0]), int(pos[1] - arc))

        # Previous pitch marks stay visible like a heatmap.
        for previous_index, previous in enumerate(mapped_points[:delivery_index]):
            cv2.circle(frame, tuple(previous.astype(int)), 17, (255, 255, 255), 2, cv2.LINE_AA)
            cv2.circle(frame, tuple(previous.astype(int)), 10, _hex_to_bgr(get_pitch_zone_definition(max_points[previous_index][1], source_height)["marker_color"]), -1, cv2.LINE_AA)
            _draw_text(frame, str(previous_index + 1), (int(previous[0]) - 5, int(previous[1]) + 5), 0.42, (255, 255, 255), 1)

        trail_steps = 18
        previous = None
        for step in range(max(2, int(t * trail_steps))):
            step_t = step / max(1, trail_steps - 1)
            if step_t > t:
                break
            if step_t < 0.62:
                leg_t = step_t / 0.62
                trail_pos = release + leg_t * (first_leg_end - release)
                trail_arc = 76 * np.sin(np.pi * leg_t)
            else:
                leg_t = (step_t - 0.62) / 0.38
                trail_pos = second_leg_start + leg_t * (wicket_target - second_leg_start)
                trail_arc = 28 * np.sin(np.pi * leg_t)
            current = (int(trail_pos[0]), int(trail_pos[1] - trail_arc))
            if previous is not None:
                cv2.line(frame, previous, current, (0, 245, 255), 4, cv2.LINE_AA)
            previous = current

        cv2.circle(frame, tuple(pitch_point.astype(int)), 24, (255, 255, 255), 2, cv2.LINE_AA)
        if t >= 0.58:
            pulse = int(10 + 8 * abs(np.sin(frame_no * 0.35)))
            cv2.circle(frame, tuple(pitch_point.astype(int)), pulse + 16, marker_color, 2, cv2.LINE_AA)
            cv2.circle(frame, tuple(pitch_point.astype(int)), 11, marker_color, -1, cv2.LINE_AA)

        cv2.circle(frame, ball, 12, (0, 242, 255), -1, cv2.LINE_AA)
        cv2.circle(frame, ball, 18, (0, 242, 255), 2, cv2.LINE_AA)

        _draw_text(frame, "THIRDEYE PITCH TRACKING", (34, 50), 0.7, (255, 255, 255), 2)
        _draw_text(frame, f"BALL {delivery_index + 1}/{len(mapped_points)}", (34, 87), 0.62, (198, 255, 145), 2)
        _draw_text(frame, f"PITCHING: {zone['name'].upper()}", (34, 123), 0.58, (255, 255, 255), 2)
        if speed:
            _draw_text(frame, f"SPEED: {speed} km/h", (34, 158), 0.55, (255, 255, 255), 2)

        _draw_text(frame, "WICKET", (width - 172, int(height * 0.18)), 0.58, (255, 255, 255), 2)
        _draw_text(frame, f"SUMMARY: {pitch_type.upper()}", (width - 316, height - 38), 0.62, (255, 255, 255), 2)
        writer.write(frame)

    writer.release()
    return output_path
