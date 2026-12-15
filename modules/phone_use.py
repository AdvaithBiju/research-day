"""Phone use: is the rider's phone showing Google Maps (allowed) or something else,
like YouTube Shorts (violation)? Applies whether the vehicle is stopped or moving.

The phone box comes from the shared YOLOE pass. Each phone crop gets two scores:
a screen-colour score (dark-mode maps are mostly blue/teal) and CLIP zero-shot
("navigation map" vs "other app"). They are mixed 65/35 and averaged over the last
few checks, so one blurry frame can't flip the verdict.
"""
import collections

import numpy as np

from phone_monitor.phone_use import (W_CLIP, W_COLOUR, ScreenClassifier, iou,
                                     map_colour_score, pick_phone)

PHONE_LABELS = {"cell phone", "smartphone screen"}
MIRROR_LABELS = {"rear-view mirror", "side mirror"}
PROMPTS = ["cell phone", "smartphone screen", "person", "rear-view mirror", "side mirror"]
CONF = 0.1

OK_COLOR = (60, 200, 60)        # green: navigation, allowed
BAD_COLOR = (40, 40, 230)       # red: other app, violation


def held_by_rider(box, persons):
    """True if the phone's centre is on, or within arm's reach of, a person clearly bigger than it."""
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    for p in persons:
        x1, y1, x2, y2 = p["box"]
        mx = 0.15 * (x2 - x1)
        if y2 - y1 >= 2 * (box[3] - box[1]) and x1 - mx <= cx <= x2 + mx and y1 <= cy <= y2:
            return True
    return False


class Module:
    name = "phone_use"

    def __init__(self, cfg):
        self.conf = cfg.get("conf", CONF)
        self.person_conf = cfg.get("person_conf", 0.3)
        self.vote_len = cfg.get("vote_len", 7)
        self.min_votes = cfg.get("min_votes", 3)   # checks needed before any verdict
        self.hold = cfg.get("hold_frames", 10)     # processed frames a phone stays after a miss
        self.clf = ScreenClassifier()
        self.reset()

    def reset(self):
        self.votes = collections.deque(maxlen=self.vote_len)
        self.box = None
        self.age = 999

    def process(self, detections, frame_info):
        frame = frame_info["frame"]
        # On a dashcam the scooter's own mirror looks like a phone: it has no rider behind it,
        # and the mirror prompts usually claim it.
        persons = [d for d in detections if d["label"] == "person" and d["conf"] >= self.person_conf]
        mirrors = [d for d in detections if d["label"] in MIRROR_LABELS]
        dets = [d for d in detections if d["label"] in PHONE_LABELS and d["conf"] >= self.conf
                and held_by_rider(d["box"], persons)
                and not any(m["conf"] >= d["conf"] and iou(m["box"], d["box"]) > 0.4 for m in mirrors)]
        ph = pick_phone(frame, dets, self.box)
        if ph is not None and (self.box is None or iou(ph["box"], self.box) > 0.1 or self.age > self.hold):
            nb = np.array(ph["box"])
            self.box = nb if self.box is None or self.age > self.hold else 0.6 * np.array(self.box) + 0.4 * nb
            self.age = 0
            x1, y1, x2, y2 = map(int, self.box)
            pad = int(0.1 * (x2 - x1))
            crop = frame[max(0, y1 - pad):y2 + pad, max(0, x1 - pad):x2 + pad]
            if crop.size:
                self.votes.append(W_COLOUR * map_colour_score(crop) + W_CLIP * self.clf.p_map(crop))
        else:
            self.age += 1

        if self.box is None or self.age > self.hold or len(self.votes) < self.min_votes:
            return []
        p_map = float(np.mean(self.votes))
        box = [float(v) for v in self.box]
        if p_map >= 0.5:
            # Drawn on the video but not logged: navigation is allowed.
            return [{"module": self.name, "label": "Google Maps - allowed", "conf": p_map,
                     "box": box, "color": OK_COLOR, "ok": True}]
        return [{"module": self.name, "label": "distracted rider (phone, not Maps)", "conf": 1 - p_map,
                 "box": box, "color": BAD_COLOR}]
