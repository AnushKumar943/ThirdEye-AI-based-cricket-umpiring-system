# utils/trajectory.py

import numpy as np

def predict_trajectory(points, future_steps=35):

    if len(points) < 5:
        return []

    points = points[-15:]

    xs = np.array([p[0] for p in points])
    ys = np.array([p[1] for p in points])

    try:
        t_values = np.arange(len(xs))
        x_coeff = np.polyfit(t_values, xs, 1)
        y_coeff = np.polyfit(t_values, ys, 1)
    except Exception:
        return []

    future_path = []

    last_index = len(xs) - 1
    x_step = float(x_coeff[0])
    y_step = float(y_coeff[0])
    if abs(y_step) < 4:
        y_step = 8

    for i in range(1, future_steps + 1):

        t = last_index + i

        pred_x = xs[-1] + (t - last_index) * x_step
        pred_y = ys[-1] + (t - last_index) * y_step

        future_path.append(
            (int(pred_x), int(pred_y))
        )

    return future_path

def check_wicket_hit(predicted_points, frame_width, frame_height):
    """
    Simulated wicket zone.
    Middle lower region of frame is treated as stump area.
    """

    stump_left = int(frame_width * 0.43)
    stump_right = int(frame_width * 0.57)
    stump_top = int(frame_height * 0.62)
    stump_bottom = int(frame_height * 0.95)

    for x, y in predicted_points:
        if stump_left <= x <= stump_right and stump_top <= y <= stump_bottom:
            return True

    return False


def get_wicket_zone(frame_width, frame_height):
    return {
        "left": int(frame_width * 0.42),
        "right": int(frame_width * 0.58),
        "top": int(frame_height * 0.34),
        "bottom": int(frame_height * 0.82)
    }
