from core.utils import find_riders

PROMPTS = ["motorcycle", "person", "helmet", "bicycle", "bicycle rickshaw", "tricycle"]  # cycles are exempt
CONF = 0.25


class Module:
    """Rider = person seated on a motorcycle (see find_riders, YOLOE). Each rider's upper body
    is cropped from the full-resolution frame and given to a model trained on motorcyclists
    ('With Helmet' / 'Without Helmet'). A rider is flagged only when that model positively
    sees a bare head on them. Seeing a helmet, or seeing nothing, is not a violation: the old
    rule flagged every rider whose helmet it failed to find, and small or far-away riders
    were almost all false flags."""
    name = "helmet"

    def __init__(self, cfg):
        self.conf = cfg.get("conf", CONF)
        self.no_helmet_conf = cfg.get("no_helmet_conf", 0.45)  # how sure the bare-head call must be
        self.min_rider_px = cfg.get("min_rider_px", 90)        # shorter riders are too small to judge
        self.head_helmet_conf = cfg.get("head_helmet_conf", 0.45)  # YOLOE "helmet" score that overrules a bare-head call
        self.min_move = cfg.get("min_move", 0.3)                # bike must move this many bike heights before judging
        self.head_detector = None                               # trained helmet model, set by the pipeline
        self.head_check = None                                  # YOLOE head close-up, set by the pipeline
        self.reset()

    def reset(self):
        self.bikes = []  # dict(box, start, last): bikes followed across frames
        self.count = 0

    def _bike_moved(self, box):
        """Follows bikes across frames. True once this bike has moved: people sitting on or
        standing next to a parked bike were flagged as riders."""
        cx, by, bh = (box[0] + box[2]) / 2, box[3], box[3] - box[1]
        best, best_d = None, None
        for b in self.bikes:
            if b["last"] == self.count:
                continue
            d = abs(b["box"][0] + b["box"][2] - 2 * cx) / 2 + abs(b["box"][3] - by)
            if d <= max(bh, b["box"][3] - b["box"][1]) and (best is None or d < best_d):
                best, best_d = b, d
        if best is None:
            best = {"start": box}
            self.bikes.append(best)
        best["box"], best["last"] = box, self.count
        s = best["start"]
        moved = abs((s[0] + s[2]) / 2 - cx) + abs(s[3] - by)
        return moved >= self.min_move * bh

    def _judge(self, frame, box):
        """'helmet', 'no helmet' or None (can't tell) for the rider in box."""
        x1, y1, x2, y2 = (int(c) for c in box)
        w, h = x2 - x1, y2 - y1
        H, W = frame.shape[:2]
        left, top = max(0, x1 - w // 2), max(0, y1 - h // 4)
        crop = frame[top:min(H, y1 + int(0.6 * h)), left:min(W, x2 + w // 2)]
        if not crop.size or self.head_detector is None:
            return None
        found, _ = self.head_detector(crop)
        best = {}
        for d in found.get("helmet", []):
            bx1, by1, bx2, by2 = d["box"]
            cx, cy = left + (bx1 + bx2) / 2, top + (by1 + by2) / 2
            # Head must be this rider's: over the middle of their body, in the top of the box.
            if not (x1 + 0.15 * w <= cx <= x2 - 0.15 * w and cy <= y1 + 0.45 * h):
                continue
            kind = "no helmet" if "without" in d["label"] else "helmet"
            best[kind] = max(best.get(kind, 0), d["conf"])
        if "helmet" in best and best["helmet"] >= best.get("no helmet", 0) * 0.8:
            return "helmet"
        if best.get("no helmet", 0) < self.no_helmet_conf:
            return None
        # Second opinion on the head alone: the helmet model reads black / dark-visor helmets
        # as bare heads. YOLOE scored those 0.50-0.82 "helmet", real bare heads at most 0.40.
        if self.head_check is not None:
            hx1, hy1 = max(0, x1 - w // 6), max(0, y1 - h // 10)
            head = frame[hy1:min(H, y1 + int(0.35 * h)), hx1:min(W, x2 + w // 6)]
            if head.size:
                found, _ = self.head_check(head)
                if any(d["label"] in ("helmet", "motorcycle helmet") and d["conf"] >= self.head_helmet_conf
                       for d in found.get("head", [])):
                    return "helmet"
        return "no helmet"

    def process(self, detections, frame_info):
        self.count += 1
        self.bikes = [b for b in self.bikes if self.count - b["last"] <= 10]
        out = []
        for bike, p in find_riders(detections, self.conf, frame_info["shape"]):
            x1, y1, x2, y2 = p["box"]
            if not self._bike_moved(bike) or y2 - y1 < self.min_rider_px:
                continue
            if self._judge(frame_info["frame"], p["box"]) == "no helmet":
                out.append({"module": self.name, "label": "no helmet", "conf": p["conf"], "box": p["box"],
                            "person": True})
        return out
