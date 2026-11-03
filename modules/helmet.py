from core.utils import overlaps

PROMPTS = ["motorcycle", "person", "helmet", "bicycle"]  # bicycle = distractor, ignored
CONF = 0.25


class Module:
    """Rider = person box overlapping a motorcycle box. If no helmet box overlaps
    the top `head_fraction` of the rider box, flag 'no helmet'."""
    name = "helmet"

    def __init__(self, cfg):
        self.conf = cfg.get("conf", CONF)
        self.head_fraction = cfg.get("head_fraction", 0.3)

    def process(self, detections, frame_info):
        bikes, people, helmets = [], [], []
        for d in detections:
            if d["conf"] < self.conf:
                continue
            if d["label"] == "motorcycle":
                bikes.append(d["box"])
            elif d["label"] == "person":
                people.append(d)
            elif d["label"] == "helmet":
                helmets.append(d["box"])

        out = []
        for p in people:
            x1, y1, x2, y2 = p["box"]
            # Person must overlap a bike and their horizontal centre must sit over it.
            cx = (x1 + x2) / 2
            if not any(overlaps(p["box"], b) and b[0] <= cx <= b[2] for b in bikes):
                continue
            head = [x1, y1, x2, y1 + (y2 - y1) * self.head_fraction]
            if not any(overlaps(head, h) for h in helmets):
                out.append({"module": self.name, "label": "no helmet", "conf": p["conf"], "box": p["box"]})
        return out
