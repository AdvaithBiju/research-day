import cv2
import numpy as np

# BGR colour per module
COLORS = {
    "pothole": (0, 0, 255),
    "garbage": (0, 165, 255),
    "helmet": (255, 0, 255),
    "encroachment": (255, 255, 0),
    "wrong_side": (0, 255, 255),
}


def iou(a, b):
    """IoU of two boxes [x1, y1, x2, y2]."""
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter == 0:
        return 0.0
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return inter / (area_a + area_b - inter + 1e-9)


def overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


CYCLE_LABELS = {"bicycle", "bicycle rickshaw", "tricycle"}


def find_riders(detections, conf, shape, cycle_conf=0.1):
    """(motorcycle box, person detection) for each person actually seated on a motorcycle.
    Skips the camera rider's own bike, anything that is really a cycle, and people
    cut off by the frame edge."""
    H, W = shape[:2]
    keep = [d for d in detections if d["conf"] >= conf]
    cycles = [d for d in detections if d["label"] in CYCLE_LABELS and d["conf"] >= cycle_conf]
    bikes = []
    for d in keep:
        if d["label"] != "motorcycle":
            continue
        x1, y1, x2, y2 = d["box"]
        if y2 >= 0.97 * H and x2 - x1 >= 0.3 * W:  # own handlebars at the bottom of a dashcam view
            continue
        # Cycles score low, so a weak cycle match is enough when the vehicle is seen side-on.
        # Seen head-on a scooter also looks like a bicycle, so that view needs a stronger match.
        side_on = x2 - x1 >= y2 - y1
        if any(iou(d["box"], c["box"]) > 0.3 and (side_on or c["conf"] >= max(0.25, 0.5 * d["conf"]))
               for c in cycles):
            continue
        bikes.append(d["box"])

    riders = []
    margin = 0.005 * W
    for p in keep:
        if p["label"] != "person":
            continue
        x1, y1, x2, y2 = p["box"]
        if x1 <= margin or x2 >= W - margin or y2 >= H - margin:
            continue
        cx = (x1 + x2) / 2
        for b in bikes:
            bh = b[3] - b[1]
            seated = (b[0] <= cx <= b[2] and overlaps(p["box"], b) and y1 < b[1]
                      and b[1] + 0.4 * bh <= y2 <= b[3] + 0.15 * bh)  # feet at the bike, head above it
            if seated:
                riders.append((b, p))
                break
    return riders


def point_in_polygon(pt, polygon):
    poly = np.asarray(polygon, dtype=np.int32)
    return cv2.pointPolygonTest(poly, (float(pt[0]), float(pt[1])), False) >= 0


def draw(frame, violations, polygon=None):
    """Draw violations in place. violation: dict(module, label, conf, box)."""
    if polygon:
        cv2.polylines(frame, [np.asarray(polygon, np.int32)], True, COLORS["encroachment"], 2)
    for v in violations:
        x1, y1, x2, y2 = map(int, v["box"])
        c = v.get("color") or COLORS.get(v["module"], (0, 255, 0))
        cv2.rectangle(frame, (x1, y1), (x2, y2), c, 2)
        text = f'{v["module"]}: {v["label"]} {v["conf"]:.2f}'
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        cv2.rectangle(frame, (x1, max(0, y1 - th - 6)), (x1 + tw + 4, y1), c, -1)
        cv2.putText(frame, text, (x1 + 2, max(th, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
    return frame
