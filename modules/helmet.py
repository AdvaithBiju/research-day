from core.utils import find_riders, overlaps

PROMPTS = ["motorcycle", "person", "helmet", "bicycle", "bicycle rickshaw", "tricycle"]  # cycles are exempt
CONF = 0.25
HEAD_PROMPTS = ["helmet", "motorcycle helmet", "hair", "human head", "cap"]  # all but the first two are distractors
HELMET_LABELS = {"helmet", "motorcycle helmet"}


class Module:
    """Rider = person seated on a motorcycle (see find_riders). A rider is flagged only if
    no helmet box overlaps the top `head_fraction` of the rider box AND a zoomed-in
    check of the head (head_detector, set by the pipeline) finds no helmet either."""
    name = "helmet"

    def __init__(self, cfg):
        self.conf = cfg.get("conf", CONF)
        self.head_fraction = cfg.get("head_fraction", 0.3)
        self.head_detector = None

    def _helmet_on_closeup(self, frame, box):
        if self.head_detector is None:
            return False
        x1, y1, x2, y2 = (int(c) for c in box)
        w, h = x2 - x1, y2 - y1
        left, top = max(0, x1 - w // 6), max(0, y1 - h // 8)
        crop = frame[top:max(0, y1 + int(0.4 * h)), left:max(0, x2 + w // 6)]
        if not crop.size:
            return False
        found, _ = self.head_detector(crop)
        for d in found.get("head", []):
            cx = left + (d["box"][0] + d["box"][2]) / 2
            # Centre of this rider's body only, so a helmet on someone beside them doesn't count.
            if d["label"] in HELMET_LABELS and x1 + 0.2 * w <= cx <= x2 - 0.2 * w:
                return True
        return False

    def process(self, detections, frame_info):
        helmets = [d["box"] for d in detections if d["label"] == "helmet" and d["conf"] >= self.conf]
        out = []
        for _, p in find_riders(detections, self.conf, frame_info["shape"]):
            x1, y1, x2, y2 = p["box"]
            head = [x1, y1, x2, y1 + (y2 - y1) * self.head_fraction]
            if any(overlaps(head, h) for h in helmets) or self._helmet_on_closeup(frame_info["frame"], p["box"]):
                continue
            out.append({"module": self.name, "label": "no helmet", "conf": p["conf"], "box": p["box"],
                        "person": True})
        return out
