from core.utils import find_riders, iou
from modules.half_helmet import RiderVotes, assign_helmets, helmet_closeup

PROMPTS = ["motorcycle", "person", "helmet", "bicycle", "bicycle rickshaw", "tricycle"]  # cycles are exempt
CONF = 0.25


class Module:
    """Rider = person seated on a motorcycle (see find_riders, YOLOE). Each rider's upper body
    is cropped from the full-resolution frame and given to a model trained on motorcyclists
    ('With Helmet' / 'Without Helmet'). A rider is flagged only when that model positively
    sees a bare head on them. Seeing a helmet, or seeing nothing, is not a violation: the old
    rule flagged every rider whose helmet it failed to find, and small or far-away riders
    were almost all false flags.

    Riders who do wear a helmet are then checked for a half helmet (see half_helmet.py)."""
    name = "helmet"

    def __init__(self, cfg):
        self.conf = cfg.get("conf", CONF)
        self.no_helmet_conf = cfg.get("no_helmet_conf", 0.45)  # how sure the bare-head call must be
        self.min_rider_px = cfg.get("min_rider_px", 90)        # shorter riders are too small to judge
        self.head_helmet_conf = cfg.get("head_helmet_conf", 0.45)  # YOLOE "helmet" score that overrules a bare-head call
        self.min_move = cfg.get("min_move", 0.3)                # bike must move this many bike heights before judging
        self.head_detector = None                               # trained helmet model, set by the pipeline
        self.head_check = None                                  # YOLOE head close-up, set by the pipeline
        self.half_helmet = cfg.get("half_helmet", True)
        self.half_score = cfg.get("half_score", 0.9)            # average score that counts as a half helmet
        self.half_keep = cfg.get("half_keep", 0.5)              # average a flagged rider must stay above
        self.half_votes = cfg.get("half_votes", 5)              # helmet views needed before a verdict
        self.half_vote_len = cfg.get("half_vote_len", 15)       # recent views averaged
        self.half_min_px = cfg.get("half_min_px", 18)           # narrower helmets are too small to judge
        self.helmet_type = None                                 # half/full classifier, set by the pipeline
        self.reset()

    def reset(self):
        self.bikes = []  # dict(box, start, last): bikes followed across frames
        self.votes = RiderVotes(self.half_vote_len, gap=10)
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

    def _find_helmets(self, frame, boxes):
        """Helmets on the heads of these people, in frame pixels, one box per helmet."""
        found = []
        for x1, y1, x2, y2 in boxes:
            w, h = x2 - x1, y2 - y1
            left, top = int(max(0, x1 - w / 6)), int(max(0, y1 - h / 10))
            head = frame[top:int(y1 + 0.38 * h), left:int(x2 + w / 6)]
            if not head.size:
                continue
            for d in self.head_check(head)[0].get("head", []):
                a, b, c, e = d["box"]
                # A box cut by the side of the crop is half of somebody else's helmet.
                if (d["label"] in ("helmet", "motorcycle helmet") and d["conf"] >= 0.25
                        and a > 2 and c < head.shape[1] - 2):
                    found.append({"conf": d["conf"], "box": [a + left, b + top, c + left, e + top]})
        keep = []
        for d in sorted(found, key=lambda d: -d["conf"]):
            if all(iou(d["box"], k["box"]) < 0.3 for k in keep):
                keep.append(d)
        return keep

    def _half_helmets(self, frame, boxes, tracks):
        """Adds this frame's helmet views to each rider's votes."""
        helmets = assign_helmets(boxes, self._find_helmets(frame, boxes))
        for i, d in helmets.items():
            x1, y1, x2, y2 = d["box"]
            tracks[i]["seen"] += d["conf"] >= self.head_helmet_conf
            if x2 - x1 >= self.half_min_px and y1 > 2:  # y1 <= 2: helmet cut off by the frame
                tracks[i]["scores"].append(self.helmet_type.score(helmet_closeup(frame, d["box"])))

    def _is_half(self, track):
        s = track["scores"]
        # Once flagged, a rider stays flagged until the average clearly drops, so the box doesn't flicker.
        limit = self.half_keep if track["half"] else self.half_score
        track["half"] = len(s) >= self.half_votes and sum(s) / len(s) >= limit
        return track["half"]

    def process(self, detections, frame_info):
        self.count += 1
        self.bikes = [b for b in self.bikes if self.count - b["last"] <= 10]
        frame = frame_info["frame"]
        riders = [p for bike, p in find_riders(detections, self.conf, frame_info["shape"])
                  if self._bike_moved(bike) and p["box"][3] - p["box"][1] >= self.min_rider_px]
        check_type = self.half_helmet and self.helmet_type is not None and self.head_check is not None
        people, tracks = list(riders), []
        if check_type:
            tracks = [self.votes.match(p["box"], self.count) or self.votes.add(p["box"], self.count)
                      for p in riders]
            # Up close a rider's legs or bike leave the frame and find_riders drops them.
            # Their head is still visible, so keep following riders already known.
            for p in detections:
                if p["label"] == "person" and p["conf"] >= self.conf and not any(
                        iou(p["box"], q["box"]) > 0.8 for q in people):
                    t = self.votes.match(p["box"], self.count)
                    if t is not None:
                        people.append(p)
                        tracks.append(t)
            self._half_helmets(frame, [p["box"] for p in people], tracks)
        out = []
        for i, p in enumerate(people):
            label = None
            if check_type and self._is_half(tracks[i]):
                label = "half helmet"
            elif i < len(riders) and self._judge(frame, p["box"]) == "no helmet":
                # One bad frame must not overrule a helmet already seen clearly on this rider.
                if not check_type or tracks[i]["seen"] < 3:
                    label = "no helmet"
            if label:
                out.append({"module": self.name, "label": label, "conf": p["conf"], "box": p["box"],
                            "person": True})
        return out
