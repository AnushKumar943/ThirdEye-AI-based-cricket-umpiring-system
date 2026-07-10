# utils/pitch_zones.py

PITCH_ZONES = [
    {
        "name": "Bouncer / Very Short",
        "map_label": "Bouncer",
        "min_ratio": 0.00,
        "max_ratio": 0.20,
        "color": "#d8c79c",
        "marker_color": "#9a7826",
    },
    {
        "name": "Short Length",
        "map_label": "Short",
        "min_ratio": 0.20,
        "max_ratio": 0.35,
        "color": "#8e86ad",
        "marker_color": "#31277d",
    },
    {
        "name": "Good Length",
        "map_label": "Good",
        "min_ratio": 0.35,
        "max_ratio": 0.50,
        "color": "#d77c65",
        "marker_color": "#d4312f",
    },
    {
        "name": "Full Length",
        "map_label": "Full",
        "min_ratio": 0.50,
        "max_ratio": 0.62,
        "color": "#82ad70",
        "marker_color": "#14843d",
    },
    {
        "name": "Yorker / Slot",
        "map_label": "Yorker / Slot",
        "min_ratio": 0.62,
        "max_ratio": 0.85,
        "color": "#5f9f76",
        "marker_color": "#08784c",
    },
    {
        "name": "Near Batter / Full Toss",
        "map_label": "Full Toss",
        "min_ratio": 0.85,
        "max_ratio": 1.00,
        "color": "#c5a66a",
        "marker_color": "#8a5b10",
    },
]


def get_pitch_zone_definition(y, frame_height):
    ratio = y / max(frame_height, 1)

    for zone in PITCH_ZONES:
        if ratio < zone["max_ratio"]:
            return zone

    return PITCH_ZONES[-1]


def get_pitch_zone(y, frame_height):
    return get_pitch_zone_definition(y, frame_height)["name"]


def summarize_pitch_zones(points, frame_height):
    summary = {zone["name"]: 0 for zone in PITCH_ZONES}

    for x, y in points:
        zone = get_pitch_zone(y, frame_height)
        summary[zone] += 1

    if len(points) == 0:
        return summary

    return summary
