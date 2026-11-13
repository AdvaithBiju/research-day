PROMPTS = ["pile of trash bags", "rock", "stone block", "concrete block", "car", "person", "tree", "bush"]
CONF = 0.1


def _near(a, b):
    """True if two boxes touch once a is grown by its own size on every side."""
    w, h = a[2] - a[0], a[3] - a[1]
    return a[0] - w < b[2] and b[0] < a[2] + w and a[1] - h < b[3] and b[1] < a[3] + h


def _clusters(dets):
    """Groups detections whose boxes are near each other."""
    left, groups = list(dets), []
    while left:
        group, stack = [], [left.pop()]
        while stack:
            d = stack.pop()
            group.append(d)
            near = [o for o in left if _near(d["box"], o["box"]) or _near(o["box"], d["box"])]
            left = [o for o in left if o not in near]
            stack.extend(near)
        groups.append(group)
    return groups


class Module:
    """A real dump produces many 'pile of trash bags' boxes close together; a stone or a
    stray bag produces one or two. Reports a cluster of at least `min_boxes` that has
    been seen on `persist_frames` consecutive high-resolution passes. The other prompts
    are distractors that take rocks, cars etc. away from the trash prompt."""
    name = "garbage"

    def __init__(self, cfg):
        self.conf = cfg.get("conf", CONF)
        self.target = cfg.get("target", PROMPTS[0])
        self.min_boxes = cfg.get("min_boxes", 5)
        self.persist = cfg.get("persist_frames", 2)
        self.reset()

    def reset(self):
        """Forget everything from the previous source."""
        self.streak = 0

    def process(self, detections, frame_info):
        dets = [d for d in detections if d["label"] == self.target and d["conf"] >= self.conf]
        dumps = [g for g in _clusters(dets) if len(g) >= self.min_boxes]
        self.streak = self.streak + 1 if dumps else 0
        if self.streak < self.persist:
            return []
        return [{"module": self.name, "label": "garbage dump", "conf": max(d["conf"] for d in g),
                 "box": [min(d["box"][0] for d in g), min(d["box"][1] for d in g),
                         max(d["box"][2] for d in g), max(d["box"][3] for d in g)]}
                for g in dumps]
