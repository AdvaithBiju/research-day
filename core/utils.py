import cv2
import numpy as np

# BGR colour per module
COLORS = {
    "pothole": (0, 0, 255),
    "garbage": (0, 165, 255),
    "helmet": (255, 0, 255),
    "encroachment": (255, 255, 0),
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


def point_in_polygon(pt, polygon):
    poly = np.asarray(polygon, dtype=np.int32)
    return cv2.pointPolygonTest(poly, (float(pt[0]), float(pt[1])), False) >= 0


def draw(frame, violations, polygon=None):
    """Draw violations in place. violation: dict(module, label, conf, box)."""
    if polygon:
        cv2.polylines(frame, [np.asarray(polygon, np.int32)], True, COLORS["encroachment"], 2)
    for v in violations:
        x1, y1, x2, y2 = map(int, v["box"])
        c = COLORS.get(v["module"], (0, 255, 0))
        cv2.rectangle(frame, (x1, y1), (x2, y2), c, 2)
        text = f'{v["module"]}: {v["label"]} {v["conf"]:.2f}'
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        cv2.rectangle(frame, (x1, max(0, y1 - th - 6)), (x1 + tw + 4, y1), c, -1)
        cv2.putText(frame, text, (x1 + 2, max(th, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
    return frame
