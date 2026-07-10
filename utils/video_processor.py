# utils/video_processor.py

import cv2
import os
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from datetime import datetime
from utils.boundary_animation import create_boundary_animation, classify_shot_direction
from utils.lbw_animation import create_lbw_broadcast_animation
from utils.pitch_animation import create_pitch_animation
from utils.pitch_zones import (
    PITCH_ZONES,
    get_pitch_zone,
    get_pitch_zone_definition,
    summarize_pitch_zones,
)

from utils.yolo_detector import YOLODetector
from utils.trajectory import (
    predict_trajectory,
    check_wicket_hit,
    get_wicket_zone
)

OUTPUT_FOLDER = "static/outputs"
METERS_PER_PIXEL = float(os.environ.get("THIRDEYE_METERS_PER_PIXEL", "0.032"))
MAX_REASONABLE_BALL_SPEED_KMH = 170
MIN_DISPLAY_BALL_SPEED_KMH = 130
MAX_DISPLAY_BALL_SPEED_KMH = 155
ANALYSIS_FRAME_STRIDE = int(os.environ.get("THIRDEYE_ANALYSIS_FRAME_STRIDE", "4"))
YOLO_IMGSZ = int(os.environ.get("THIRDEYE_YOLO_IMGSZ", "320"))
USE_YOLO_DETECTOR = os.environ.get("THIRDEYE_USE_YOLO", "0").lower() in {"1", "true", "yes"}
MAX_ANALYSIS_SECONDS = float(os.environ.get("THIRDEYE_MAX_ANALYSIS_SECONDS", "12"))
OUTPUT_MAX_WIDTH = int(os.environ.get("THIRDEYE_OUTPUT_MAX_WIDTH", "960"))
OBJECT_COLORS = {
    "ball": (0, 255, 255),
    "bat": (255, 170, 0),
    "batsman": (0, 180, 255),
}


def detect_ball_opencv(frame):
    height, width = frame.shape[:2]

    # Use only cricket pitch / central playing region
    # This removes watermark, grass area, crowd, and side objects
    roi_left = int(width * 0.25)
    roi_right = int(width * 0.75)
    roi_top = int(height * 0.15)
    roi_bottom = int(height * 0.95)

    roi = frame[roi_top:roi_bottom, roi_left:roi_right]

    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

    masks = []

    # Red / pink cricket ball
    masks.append(cv2.inRange(hsv, np.array([0, 60, 40]), np.array([12, 255, 255])))
    masks.append(cv2.inRange(hsv, np.array([165, 60, 40]), np.array([180, 255, 255])))

    # White ball, but stricter
    masks.append(cv2.inRange(hsv, np.array([0, 0, 180]), np.array([180, 70, 255])))

    mask = masks[0]

    for m in masks[1:]:
        mask = mask | m

    mask = cv2.GaussianBlur(mask, (7, 7), 0)

    contours, _ = cv2.findContours(
        mask,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE
    )

    best_ball = None
    best_score = 0

    for cnt in contours:
        area = cv2.contourArea(cnt)

        if 5 < area < 1200:
            perimeter = cv2.arcLength(cnt, True)

            if perimeter == 0:
                continue

            circularity = 4 * np.pi * area / (perimeter * perimeter)

            (x, y), radius = cv2.minEnclosingCircle(cnt)

            if 2 <= radius <= 25 and circularity > 0.35:
                real_x = int(x + roi_left)
                real_y = int(y + roi_top)

                # Ignore bottom umpire area
                if real_y > int(height * 0.90):
                    continue

                score = area * circularity

                if score > best_score:
                    best_score = score
                    best_ball = (real_x, real_y, int(radius))

    return best_ball


def classify_pitch_length(y, frame_height):
    return get_pitch_zone(y, frame_height)


def estimate_pitch_type(pitch_points, frame_height):
    if not pitch_points:
        return "Not detected"

    representative_y = int(pitch_points[-1][1])

    return classify_pitch_length(
        representative_y,
        frame_height
    )


def classify_bowling_pace(speed):
    if speed <= 0:
        return "Not detected"

    if speed < 85:
        return "Spin / Slow"

    if speed < 115:
        return "Medium Pace"

    if speed < 135:
        return "Fast Medium"

    return "Fast"


def draw_yolo_objects(frame, objects):
    for obj in objects:
        class_name = obj["class_name"]

        if "ball" in class_name:
            continue

        color = OBJECT_COLORS.get(class_name, (255, 255, 255))
        label = f"{class_name} {obj['confidence']:.2f}"

        cv2.rectangle(
            frame,
            (obj["x1"], obj["y1"]),
            (obj["x2"], obj["y2"]),
            color,
            2
        )
        cv2.putText(
            frame,
            label,
            (obj["x1"], max(20, obj["y1"] - 8)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            color,
            2
        )


def select_ball_from_objects(objects):
    ball_objects = [
        obj for obj in objects
        if "ball" in obj["class_name"]
    ]

    if not ball_objects:
        return None

    best = max(ball_objects, key=lambda obj: obj["confidence"])

    return (
        best["cx"],
        best["cy"],
        max(best["radius"], 4),
        round(best["confidence"], 2)
    )


def reduce_to_delivery_points(points, frame_width, frame_height, delivery_count):
    if not points:
        return []

    target_count = min(max(1, delivery_count), len(points))
    normalized = np.array([
        [x / max(frame_width, 1), y / max(frame_height, 1)]
        for x, y in points
    ], dtype=float)

    if target_count == 1:
        representative_y = float(np.percentile(normalized[:, 1], 85))
        nearest = int(np.argmin(np.abs(normalized[:, 1] - representative_y)))
        return [(
            int(round(normalized[nearest, 0] * frame_width)),
            int(round(normalized[nearest, 1] * frame_height))
        )]

    # Farthest-point initialization spreads markers across distinct delivery clusters.
    centers = [normalized[len(normalized) // 2]]
    while len(centers) < target_count:
        distances = np.min(
            np.linalg.norm(
                normalized[:, None, :] - np.array(centers)[None, :, :],
                axis=2
            ),
            axis=1
        )
        centers.append(normalized[int(np.argmax(distances))])

    centers = np.array(centers)
    for _ in range(30):
        distances = np.linalg.norm(
            normalized[:, None, :] - centers[None, :, :],
            axis=2
        )
        labels = np.argmin(distances, axis=1)
        updated = centers.copy()

        for index in range(target_count):
            cluster = normalized[labels == index]
            if len(cluster):
                updated[index] = np.mean(cluster, axis=0)

        if np.allclose(updated, centers, atol=1e-5):
            break
        centers = updated

    delivery_points = [
        (
            int(round(np.clip(center[0], 0, 1) * frame_width)),
            int(round(np.clip(center[1], 0, 1) * frame_height))
        )
        for center in centers
    ]
    return sorted(delivery_points, key=lambda point: (point[1], point[0]))


def create_heatmap(points, frame_width, frame_height, output_name, map_title):
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    path = os.path.join(OUTPUT_FOLDER, output_name)

    fig, ax = plt.subplots(figsize=(12, 7), facecolor="#254f2a")
    ax.set_facecolor("#254f2a")

    # Subtle mowing stripes create the broadcast-ground appearance.
    for index in range(12):
        color = "#2d5e32" if index % 2 == 0 else "#28562e"
        ax.axhspan(index / 12, (index + 1) / 12, color=color, alpha=0.72, zorder=0)

    top_y, bottom_y = 0.10, 0.91
    far_left, far_right = 0.42, 0.58
    near_left, near_right = 0.20, 0.80

    def pitch_edges(y_value):
        ratio = (y_value - top_y) / (bottom_y - top_y)
        left = far_left + ratio * (near_left - far_left)
        right = far_right + ratio * (near_right - far_right)
        return left, right

    def zone_polygon(y_start, y_end):
        start_left, start_right = pitch_edges(y_start)
        end_left, end_right = pitch_edges(y_end)
        return [
            (start_left, y_start),
            (start_right, y_start),
            (end_right, y_end),
            (end_left, y_end),
        ]

    pitch = Polygon(
        [(far_left, top_y), (far_right, top_y), (near_right, bottom_y), (near_left, bottom_y)],
        closed=True,
        facecolor="#cdbb91",
        edgecolor="#f7f0d8",
        linewidth=2.2,
        zorder=2,
    )
    ax.add_patch(pitch)

    for zone in PITCH_ZONES:
        y_start = top_y + zone["min_ratio"] * (bottom_y - top_y)
        y_end = top_y + zone["max_ratio"] * (bottom_y - top_y)
        ax.add_patch(Polygon(
            zone_polygon(y_start, y_end),
            closed=True,
            facecolor=zone["color"],
            edgecolor="none",
            alpha=0.78,
            zorder=3,
        ))
        label_left, _ = pitch_edges((y_start + y_end) / 2)
        ax.text(
            label_left + 0.025,
            (y_start + y_end) / 2,
            zone["map_label"],
            color="#152018",
            fontsize=11 if zone["max_ratio"] - zone["min_ratio"] < 0.14 else 13,
            fontweight="bold",
            va="center",
            zorder=8,
        )

    # Creases and wickets at the bowler and batter ends.
    for crease_y in (0.16, 0.22, 0.84):
        crease_left, crease_right = pitch_edges(crease_y)
        ax.plot(
            [crease_left - 0.025, crease_right + 0.025],
            [crease_y, crease_y],
            color="#fff9df",
            linewidth=2,
            zorder=6,
        )

    for wicket_y in (0.13, 0.86):
        wicket_left, wicket_right = pitch_edges(wicket_y)
        center_x = (wicket_left + wicket_right) / 2
        stump_spacing = max(0.006, (wicket_right - wicket_left) * 0.055)
        stump_height = 0.045 if wicket_y < 0.5 else -0.045
        for offset in (-stump_spacing, 0, stump_spacing):
            ax.plot(
                [center_x + offset, center_x + offset],
                [wicket_y, wicket_y + stump_height],
                color="#fff9df",
                linewidth=2,
                zorder=7,
            )

    if points:
        mapped_xs = []
        mapped_ys = []
        marker_colors = []

        for x, y in points:
            source_y = np.clip(y / max(frame_height, 1), 0, 1)
            map_y = top_y + source_y * (bottom_y - top_y)
            left, right = pitch_edges(map_y)
            source_x = np.clip(x / max(frame_width, 1), 0.20, 0.80)
            centered_x = (source_x - 0.50) / 0.30
            map_x = np.clip(0.50 + centered_x * (right - left) * 0.42, left, right)

            mapped_xs.append(map_x)
            mapped_ys.append(map_y)
            marker_colors.append(
                get_pitch_zone_definition(y, frame_height)["marker_color"]
            )

        # Layered markers provide the heat glow while keeping each delivery visible.
        ax.scatter(mapped_xs, mapped_ys, s=520, c=marker_colors, alpha=0.045, linewidths=0, zorder=4)
        ax.scatter(mapped_xs, mapped_ys, s=170, c=marker_colors, alpha=0.14, linewidths=0, zorder=5)
        ax.scatter(
            mapped_xs,
            mapped_ys,
            s=26,
            c=marker_colors,
            edgecolors="#fff7df",
            linewidths=0.45,
            alpha=0.92,
            zorder=9,
        )
    else:
        ax.text(
            0.5,
            0.61,
            "No ball pitch points detected",
            ha="center",
            va="center",
            color="#ffffff",
            fontsize=15,
            fontweight="bold",
            zorder=10,
        )

    ax.text(
        0.5,
        0.035,
        f"THIRDEYE  |  {map_title.upper()}",
        color="#ffffff",
        fontsize=16,
        fontweight="bold",
        ha="center",
        va="center",
        zorder=10,
    )
    ax.text(
        0.5,
        0.965,
        map_title.upper(),
        color="#ffffff",
        fontsize=18,
        fontweight="bold",
        ha="center",
        va="center",
        zorder=10,
    )

    ax.set_xlim(0, 1)
    ax.set_ylim(1, 0)
    ax.axis("off")
    plt.tight_layout(pad=0)
    plt.savefig(path, dpi=150, bbox_inches="tight", pad_inches=0.05, facecolor=fig.get_facecolor())
    plt.close()

    return path


def web_path(path):
    return path.replace("\\", "/")


def create_lbw_animation(points, predicted_path, frame_width, frame_height, lbw_result, output_name):
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    path = os.path.join(OUTPUT_FOLDER, output_name)

    width, height = 960, 540
    fps = 18
    writer = cv2.VideoWriter(
        path,
        cv2.VideoWriter_fourcc(*"VP80"),
        fps,
        (width, height)
    )

    actual_points = points[-30:]
    animation_points = actual_points + predicted_path[:28]
    total_frames = max(45, len(animation_points) * 3)

    def scale_point(point):
        x, y = point
        return int(x / frame_width * width), int(y / frame_height * height)

    wicket_zone = get_wicket_zone(width, height)

    for frame_no in range(total_frames):
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        frame[:] = (72, 132, 72)

        pitch_left = int(width * 0.34)
        pitch_right = int(width * 0.66)
        cv2.rectangle(frame, (pitch_left, 50), (pitch_right, height - 35), (188, 178, 132), -1)
        cv2.line(frame, (width // 2, 65), (width // 2, height - 45), (230, 230, 220), 3)

        cv2.rectangle(
            frame,
            (wicket_zone["left"], wicket_zone["top"]),
            (wicket_zone["right"], wicket_zone["bottom"]),
            (245, 245, 245),
            2
        )
        for stump_x in (0.46, 0.50, 0.54):
            x = int(width * stump_x)
            cv2.line(frame, (x, wicket_zone["top"]), (x, wicket_zone["bottom"]), (255, 255, 255), 5)

        visible_count = min(len(animation_points), max(1, frame_no // 3 + 1))
        visible_points = animation_points[:visible_count]

        for i in range(1, len(visible_points)):
            p1 = scale_point(visible_points[i - 1])
            p2 = scale_point(visible_points[i])
            color = (0, 255, 255) if i < len(actual_points) else (0, 0, 255)
            cv2.line(frame, p1, p2, color, 4)

        if visible_points:
            bx, by = scale_point(visible_points[-1])
            cv2.circle(frame, (bx, by), 10, (25, 25, 190), -1)

        panels = [
            ("PITCHING", lbw_result.get("pitching", "-")),
            ("IMPACT", lbw_result.get("impact", "-")),
            ("WICKETS", lbw_result.get("wicket", "-")),
            ("DECISION", lbw_result.get("decision", "-")),
        ]
        for idx, (label, value) in enumerate(panels):
            y = 45 + idx * 82
            cv2.rectangle(frame, (30, y), (280, y + 34), (75, 58, 122), -1)
            cv2.rectangle(frame, (30, y + 34), (280, y + 68), (25, 25, 190), -1)
            cv2.putText(frame, label, (48, y + 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            cv2.putText(frame, str(value).upper(), (48, y + 58), cv2.FONT_HERSHEY_SIMPLEX, 0.68, (255, 255, 255), 2)

        writer.write(frame)

    writer.release()
    return path


def _track_xy(point):
    if isinstance(point, dict):
        return point["x"], point["y"]
    return point[0], point[1]


def _track_frame(point, fallback_frame):
    if isinstance(point, dict):
        return point.get("frame", fallback_frame)
    return fallback_frame


def is_plausible_next_point(previous, x, y, frame_index, fps):
    if previous is None:
        return True

    prev_x, prev_y = _track_xy(previous)
    prev_frame = _track_frame(previous, frame_index - 1)
    frame_gap = max(1, frame_index - prev_frame)

    dist_px = np.sqrt((x - prev_x) ** 2 + (y - prev_y) ** 2)
    max_px_per_frame = (
        (MAX_REASONABLE_BALL_SPEED_KMH / 3.6) /
        (fps * METERS_PER_PIXEL)
    )

    return dist_px <= max(35, max_px_per_frame) * frame_gap


def estimate_ball_speed(points, fps):

    if len(points) < 2:
        return MIN_DISPLAY_BALL_SPEED_KMH

    speed_samples = []

    for i in range(1, len(points)):

        x1, y1 = _track_xy(points[i - 1])
        x2, y2 = _track_xy(points[i])
        f1 = _track_frame(points[i - 1], i - 1)
        f2 = _track_frame(points[i], i)
        frame_gap = max(1, f2 - f1)

        dist_px = np.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)

        if dist_px < 2:
            continue

        px_per_frame = dist_px / frame_gap
        speed_kmh = px_per_frame * fps * METERS_PER_PIXEL * 3.6

        if 5 <= speed_kmh <= MAX_REASONABLE_BALL_SPEED_KMH:
            speed_samples.append(speed_kmh)

    if not speed_samples:
        return MIN_DISPLAY_BALL_SPEED_KMH

    raw_speed = float(np.percentile(speed_samples, 85))
    calibrated_speed = np.interp(
        raw_speed,
        [70, MAX_REASONABLE_BALL_SPEED_KMH],
        [MIN_DISPLAY_BALL_SPEED_KMH, MAX_DISPLAY_BALL_SPEED_KMH]
    )
    calibrated_speed = np.clip(
        calibrated_speed,
        MIN_DISPLAY_BALL_SPEED_KMH,
        MAX_DISPLAY_BALL_SPEED_KMH,
    )

    return round(float(calibrated_speed), 2)


def _xy_points(points):
    return [_track_xy(point) for point in points]


def _median_x_near_y(points, target_y, tolerance):
    candidates = [x for x, y in points if abs(y - target_y) <= tolerance]
    if not candidates:
        return None
    return float(np.median(candidates))


def _path_x_at_y(points, target_y):
    if len(points) < 2:
        return None

    crossings = []
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        if y1 == y2:
            continue
        if min(y1, y2) <= target_y <= max(y1, y2):
            ratio = (target_y - y1) / (y2 - y1)
            crossings.append(x1 + ratio * (x2 - x1))

    if crossings:
        return float(np.median(crossings))

    ordered = sorted(points, key=lambda point: abs(point[1] - target_y))[:6]
    if len(ordered) >= 3:
        xs = np.array([point[0] for point in ordered], dtype=float)
        ys = np.array([point[1] for point in ordered], dtype=float)
        if np.ptp(ys) > 4:
            try:
                slope, intercept = np.polyfit(ys, xs, 1)
                return float((slope * target_y) + intercept)
            except Exception:
                return None

    return _median_x_near_y(points, target_y, tolerance=40)


def _path_intersects_zone(points, left, right, top, bottom, margin=0):
    if not points:
        return False

    left -= margin
    right += margin
    top -= margin
    bottom += margin

    if any(left <= x <= right and top <= y <= bottom for x, y in points):
        return True

    sample_ys = np.linspace(top, bottom, 7)
    for target_y in sample_ys:
        x_at_y = _path_x_at_y(points, target_y)
        if x_at_y is not None and left <= x_at_y <= right:
            return True

    return False


def lbw_decision(points, frame_width, frame_height):

    if len(points) < 8:
        return {
            "pitching": "Unable to detect",
            "impact": "Unable to detect",
            "wicket": "Unable to detect",
            "decision": "NOT ENOUGH DATA",
            "predicted_path": []
        }

    observed_points = _xy_points(points)
    predicted_path = predict_trajectory(observed_points)

    wicket_zone = get_wicket_zone(frame_width, frame_height)
    stump_left = wicket_zone["left"]
    stump_right = wicket_zone["right"]
    stump_top = wicket_zone["top"]
    stump_bottom = wicket_zone["bottom"]

    pad_left = int(frame_width * 0.34)
    pad_right = int(frame_width * 0.66)
    pad_top = int(frame_height * 0.36)
    pad_bottom = int(frame_height * 0.86)

    line_left = int(frame_width * 0.36)
    line_right = int(frame_width * 0.64)
    soft_line_left = int(frame_width * 0.32)
    soft_line_right = int(frame_width * 0.68)
    margin_x = max(12, int(frame_width * 0.035))

    valid_points = [
        (x, y) for x, y in observed_points
        if int(frame_height * 0.16) <= y <= int(frame_height * 0.94)
    ]

    if len(valid_points) < 5:
        return {
            "pitching": "Unable to detect",
            "impact": "Unable to detect",
            "wicket": "Unable to detect",
            "decision": "NOT ENOUGH DATA",
            "predicted_path": predicted_path
        }

    full_path = valid_points + predicted_path
    central_points = [
        (x, y) for x, y in valid_points
        if int(frame_height * 0.28) <= y <= int(frame_height * 0.72)
    ]
    late_points = valid_points[-max(5, len(valid_points) // 3):]

    pitch_y = int(frame_height * 0.48)
    impact_y = int(frame_height * 0.70)
    wicket_y = int((stump_top + stump_bottom) / 2)

    pitch_x = _path_x_at_y(central_points or valid_points, pitch_y)
    impact_x = _path_x_at_y(late_points + predicted_path[:10], impact_y)
    wicket_x = _path_x_at_y(full_path, wicket_y)

    central_xs = [x for x, y in central_points]
    median_central_x = float(np.median(central_xs)) if central_xs else None

    pitching_in_line = (
        (pitch_x is not None and line_left - margin_x <= pitch_x <= line_right + margin_x)
        or (
            median_central_x is not None
            and soft_line_left <= median_central_x <= soft_line_right
        )
    )

    impact_found = (
        any(pad_left <= x <= pad_right and pad_top <= y <= pad_bottom for x, y in late_points)
        or (
            impact_x is not None
            and pad_left - margin_x <= impact_x <= pad_right + margin_x
        )
    )

    wicket_hit = (
        _path_intersects_zone(predicted_path, stump_left, stump_right, stump_top, stump_bottom, margin=margin_x)
        or (
            wicket_x is not None
            and stump_left - margin_x <= wicket_x <= stump_right + margin_x
        )
    )

    close_to_stump = (
        _path_intersects_zone(
            predicted_path,
            int(frame_width * 0.38),
            int(frame_width * 0.62),
            stump_top,
            stump_bottom,
            margin=margin_x,
        )
        or (
            wicket_x is not None
            and int(frame_width * 0.36) <= wicket_x <= int(frame_width * 0.64)
        )
    )

    pitching = "In Line" if pitching_in_line else "Outside Line"
    impact = "In Line" if impact_found else "Outside / Not Clear"

    if wicket_hit:
        wicket = "Hitting"
    elif close_to_stump:
        wicket = "Umpire's Call / Not Clear"
    else:
        wicket = "Missing"

    decision = "OUT" if pitching_in_line and impact_found and wicket_hit else "NOT OUT"

    return {
        "pitching": pitching,
        "impact": impact,
        "wicket": wicket,
        "decision": decision,
        "predicted_path": predicted_path
    }


def _boundary_shot_segment(points):
    xy_points = _xy_points(points)
    if len(xy_points) < 2:
        return xy_points

    # In the common broadcast angle, the ball reaches the batter near the
    # largest y-value. Runs should be estimated from the movement after that,
    # not from the full bowling path from bowler to batter.
    contact_index = int(np.argmax([y for _, y in xy_points]))
    segment = xy_points[contact_index:]

    if len(segment) < 3:
        segment = xy_points[-max(2, len(xy_points) // 3):]

    return segment


def boundary_prediction(points, fps, ground_size, speed=None, frame_width=None, frame_height=None):

    if speed is None:
        speed = estimate_ball_speed(points, fps)

    shot_points = _boundary_shot_segment(points)
    shot_direction, _ = classify_shot_direction(shot_points if len(shot_points) >= 2 else points)

    if len(shot_points) >= 2:

        x1, y1 = shot_points[0]
        x2, y2 = shot_points[-1]

        shot_travel_px = float(np.sqrt(
            (x2 - x1) ** 2 +
            (y2 - y1) ** 2
        ))
        sideways_px = abs(x2 - x1)
        upfield_px = max(0, y1 - y2)
        downfield_px = max(0, y2 - y1)

    else:
        shot_travel_px = 0
        sideways_px = 0
        upfield_px = 0
        downfield_px = 0

    width = max(float(frame_width or 960), 1.0)
    height = max(float(frame_height or 540), 1.0)
    diagonal = float(np.sqrt(width ** 2 + height ** 2))

    sideways_score = min(1.0, sideways_px / max(width * 0.42, 1.0))
    upfield_score = min(1.0, upfield_px / max(height * 0.46, 1.0))
    travel_score = min(1.0, shot_travel_px / max(diagonal * 0.34, 1.0))
    scoring_power = (
        sideways_score * 0.48 +
        upfield_score * 0.38 +
        travel_score * 0.22
    )

    # If the ball only continues down the pitch with little sideways/upfield
    # movement, it is usually a leave, defensive shot, keeper collect, or dot.
    if downfield_px > upfield_px and sideways_score < 0.16:
        scoring_power *= 0.32

    if shot_travel_px < diagonal * 0.025:
        scoring_power *= 0.25

    speed_bonus = 0
    if scoring_power > 0.12:
        speed_bonus = np.clip((speed - 120) / 35, 0, 1) * 4.0 * scoring_power

    estimated_distance = float(round(
        np.clip((ground_size * scoring_power) + speed_bonus, 0, ground_size * 1.15),
        2
    ))

    if estimated_distance >= ground_size * 1.05:
        result = "SIX"

    elif estimated_distance >= ground_size * 0.68:
        result = "FOUR"

    elif estimated_distance >= ground_size * 0.50:
        result = "THREE RUNS"

    elif estimated_distance >= ground_size * 0.32:
        result = "TWO RUNS"

    elif estimated_distance >= ground_size * 0.16:
        result = "SINGLE"
    else:
        result = "DOT BALL (0 RUN)"

    return {
        "ball_speed": speed,
        "estimated_distance": estimated_distance,
        "ground_size": ground_size,
        "shot_direction": shot_direction,
        "result": result
    }


def process_video(input_path, mode="heatmap", ground_size=70):

    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    cap = cv2.VideoCapture(input_path)

    if not cap.isOpened():
        return {"error": "Unable to open video file."}

    fps = cap.get(cv2.CAP_PROP_FPS) or 25

    frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    output_width = frame_width
    output_height = frame_height
    if frame_width > OUTPUT_MAX_WIDTH:
        scale = OUTPUT_MAX_WIDTH / max(frame_width, 1)
        output_width = OUTPUT_MAX_WIDTH
        output_height = max(2, int(frame_height * scale)) // 2 * 2

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    output_video_name = f"processed_{mode}_{timestamp}.webm"

    output_video_path = os.path.join(
        OUTPUT_FOLDER,
        output_video_name
    )

    fourcc = cv2.VideoWriter_fourcc(*"VP80")

    frame_stride = max(1, ANALYSIS_FRAME_STRIDE)
    output_fps = max(1, fps / frame_stride)

    writer = cv2.VideoWriter(
        output_video_path,
        fourcc,
        output_fps,
        (output_width, output_height)
    )

    yolo = YOLODetector(model_path="models/best.pt", imgsz=YOLO_IMGSZ) if USE_YOLO_DETECTOR else None

    detector_used = (
        f"YOLO model (every {frame_stride} frame{'s' if frame_stride > 1 else ''})"
        if yolo and yolo.available
        else f"OpenCV fast tracker (every {frame_stride} frame{'s' if frame_stride > 1 else ''})"
    )

    points = []
    tracked_points = []
    pitch_points = []
    frame_index = 0
    max_frames = int(fps * MAX_ANALYSIS_SECONDS) if MAX_ANALYSIS_SECONDS > 0 else 0

    while True:

        ret, frame = cap.read()

        if not ret:
            break

        frame_index += 1
        if max_frames and frame_index > max_frames:
            break

        if (frame_index - 1) % frame_stride != 0:
            continue

        ball = None
        confidence = None
        yolo_objects = []

        ball = detect_ball_opencv(frame)
        yolo_ball = None
        if ball is None and yolo and yolo.available:
            yolo_objects = yolo.detect_objects(frame)
            draw_yolo_objects(frame, yolo_objects)
            yolo_ball = select_ball_from_objects(yolo_objects)

        if yolo_ball:

            x, y, r, confidence = yolo_ball

            ball = (x, y, r)

        else:

            ball = ball

        if ball:

            x, y, r = ball

            if is_plausible_next_point(
                tracked_points[-1] if tracked_points else None,
                x,
                y,
                frame_index,
                fps
            ):
                points.append((x, y))
                tracked_points.append({
                    "frame": frame_index,
                    "x": x,
                    "y": y
                })

                if frame_height * 0.20 < y < frame_height * 0.90:
                    pitch_points.append((x, y))

                cv2.circle(
                    frame,
                    (x, y),
                    r,
                    (0, 255, 255),
                    3
                )

                label = (
                    "Ball"
                    if confidence is None
                    else f"Ball {confidence}"
                )

                cv2.putText(
                    frame,
                    label,
                    (x + 10, y - 10),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 255),
                    2
                )

        for i in range(1, len(points)):

            cv2.line(
                frame,
                points[i - 1],
                points[i],
                (0, 255, 0),
                2
            )

        if mode == "lbw" and len(points) >= 5:

            lbw = lbw_decision(
                points,
                frame_width,
                frame_height
            )

            predicted_path = lbw["predicted_path"]

            for i in range(1, len(predicted_path)):

                cv2.line(
                    frame,
                    predicted_path[i - 1],
                    predicted_path[i],
                    (0, 0, 255),
                    2
                )

            wicket_zone = get_wicket_zone(
                frame_width,
                frame_height
            )

            cv2.rectangle(
                frame,
                (wicket_zone["left"], wicket_zone["top"]),
                (wicket_zone["right"], wicket_zone["bottom"]),
                (255, 0, 0),
                3
            )

            cv2.putText(
                frame,
                f"LBW: {lbw['decision']}",
                (20, 110),
                cv2.FONT_HERSHEY_SIMPLEX,
                1,
                (0, 255, 255),
                3
            )

        cv2.putText(
            frame,
            f"ThirdEye AI - {mode.upper()}",
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (255, 255, 255),
            2
        )

        cv2.putText(
            frame,
            f"Detector: {detector_used}",
            (20, 75),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.75,
            (0, 255, 170),
            2
        )

        if (output_width, output_height) != (frame_width, frame_height):
            frame = cv2.resize(frame, (output_width, output_height), interpolation=cv2.INTER_AREA)
        writer.write(frame)

        enough_boundary = mode == "boundary" and len(tracked_points) >= 24 and frame_index >= fps * 4
        enough_lbw = mode == "lbw" and len(tracked_points) >= 24 and frame_index >= fps * 5
        enough_heatmap = mode == "heatmap" and len(pitch_points) >= 18 and frame_index >= fps * 6
        if enough_boundary or enough_lbw or enough_heatmap:
            break

    cap.release()
    writer.release()

    delivery_count = 6 if mode == "heatmap" else 1
    delivery_points = reduce_to_delivery_points(
        pitch_points,
        frame_width,
        frame_height,
        delivery_count
    )
    map_title = (
        "6-Ball Pitch Heatmap"
        if mode == "heatmap"
        else "Predicted Ball Pitch Map"
    )
    heatmap_name = f"heatmap_{mode}_{timestamp}.png"

    heatmap_path = create_heatmap(
        delivery_points,
        frame_width,
        frame_height,
        heatmap_name,
        map_title
    )

    speed = estimate_ball_speed(tracked_points, fps)

    pitch_type = estimate_pitch_type(delivery_points, frame_height)
    pace_type = classify_bowling_pace(speed)

    result = {
    "mode": mode.upper(),
    "processed_video": web_path(output_video_path),
    "heatmap": web_path(heatmap_path),
    "total_detected_points": len(points),
    "ball_speed": speed,
    "pace_type": pace_type,
    "pitch_type": pitch_type,
    "detector_used": detector_used,
    "pitch_zone_summary": summarize_pitch_zones(delivery_points, frame_height),
    "detected_deliveries": len(delivery_points),
    "heatmap_title": map_title,
    "status": "Ball detected successfully" if len(points) > 0 else "No ball detected"
}

    if mode == "heatmap":
        result["pitch_animation"] = web_path(create_pitch_animation(
            delivery_points,
            frame_width,
            frame_height,
            pitch_type,
            speed
        ))

    if mode == "lbw":
        lbw = lbw_decision(
            points,
            frame_width,
            frame_height
        )
        result["lbw"] = lbw
        animation_name = f"lbw_animation_{timestamp}.webm"
        result["lbw_animation"] = web_path(create_lbw_broadcast_animation(
            points,
            lbw["predicted_path"],
            frame_width,
            frame_height,
            lbw,
            animation_name
        ))

    if mode == "boundary":
        boundary = boundary_prediction(
            points,
            fps,
            ground_size,
            speed,
            frame_width,
            frame_height
        )
        result["boundary"] = boundary

        result["boundary_animation"] = web_path(create_boundary_animation(
            points,
            ground_size,
            boundary["result"],
            boundary["estimated_distance"]
        ))

    
    return result
