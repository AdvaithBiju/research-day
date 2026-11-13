"""Wrong-side riding: works out which way each ridden motorcycle faces and flags the ones
facing against most of the other traffic. Facing does not depend on camera movement.
Red in the middle of a bike = tail-light (going away). No red plus a lamp-shaped bright
white patch = headlight (coming towards the camera). Each bike votes over many frames."""
import cv2
import numpy as np

from core.utils import find_riders

PROMPTS = ["motorcycle", "person", "bicycle", "bicycle rickshaw", "tricycle"]
CONF = 0.25


def _has_headlight(white, area_min=0.006, fill_min=0.45, aspect_max=3.0):
    """True if a white patch is shaped like a lamp: solid and roughly round or oval.
    A white or light shirt hanging over the bike shows up as thin, wide, ragged streaks
    instead (measured: lamps fill ~63% of their bounding box at width ~1.5x height;
    shirt streaks fill ~24% at ~5x), so those don't count."""
    n, _, stats, _ = cv2.connectedComponentsWithStats(white.astype(np.uint8))
    for x, y, w, h, area in stats[1:]:
        if (area / white.size >= area_min and area / (w * h) >= fill_min
                and 1 / aspect_max <= w / h <= aspect_max):
            return True
    return False


def read_facing(frame, bike, red_min=0.0015):
    """'rear', 'front', or None when the bike gives no clear signal."""
    x1, y1, x2, y2 = (int(c) for c in bike)
    w = x2 - x1
    centre = frame[max(0, y1):max(0, y2), max(0, x1 + w // 4):max(0, x2 - w // 4)]
    if not centre.size:
        return None
    hsv = cv2.cvtColor(centre, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    if (((h < 8) | (h > 172)) & (s > 130) & (v > 110)).mean() >= red_min:
        return "rear"
    if _has_headlight((v > 235) & (s < 40)):
        return "front"
    return None


class Module:
    name = "wrong_side"

    def __init__(self, cfg):
        self.conf = cfg.get("conf", CONF)
        self.min_votes = cfg.get("min_votes", 5)        # clear readings a bike needs
        self.vote_share = cfg.get("vote_share", 0.75)   # share of readings that must agree
        self.min_others = cfg.get("min_others", 3)      # other bikes needed to call a majority
        self.majority = cfg.get("majority", 0.6)        # share of other bikes facing one way
        self.settle_s = cfg.get("settle_s", 20)         # live sources: wait this long before judging
        self.history_s = cfg.get("history_s", 60)       # live sources: traffic compared against
        self.max_gap = cfg.get("max_gap", 8)            # processed frames a track survives unseen
        self.reset()

    def reset(self):
        """Forget everything from the previous source."""
        self.tracks = []    # bikes currently followed
        self.finished = []  # bikes no longer in view, still needed for the majority
        self.count = 0
        self.now = 0.0

    def _match(self, bike):
        """Nearest track of about the same size; a sudden size jump is a different bike."""
        cx, cy, w, h = (bike[0] + bike[2]) / 2, (bike[1] + bike[3]) / 2, bike[2] - bike[0], bike[3] - bike[1]
        best, best_d = None, None
        for tr in self.tracks:
            b = tr["box"]
            bw, bh = b[2] - b[0], b[3] - b[1]
            if tr["last"] == self.count or not (0.6 <= w / max(bw, 1) <= 1.6 and 0.75 <= h / max(bh, 1) <= 1.33):
                continue
            d = ((cx - (b[0] + b[2]) / 2) ** 2 + (cy - (b[1] + b[3]) / 2) ** 2) ** 0.5
            if d <= max(w, bw) and (best is None or d < best_d):
                best, best_d = tr, d
        return best

    def _keep_evidence(self, tr, frame, person, frame_number, t):
        """Crops the biggest view of the rider now, since judging happens later."""
        x1, y1, x2, y2 = (int(c) for c in person["box"])
        height = y2 - y1
        if height <= tr["best_height"]:
            return
        pad = int(0.5 * max(x2 - x1, height))
        H, W = frame.shape[:2]
        left, top = max(0, x1 - pad), max(0, y1 - pad)
        tr["best_height"] = height
        tr["evidence"] = {
            "crop": frame[top:min(H, y2 + pad), left:min(W, x2 + pad)].copy(),
            "box": [x1 - left, y1 - top, x2 - left, y2 - top],
            "conf": person["conf"], "frame_number": frame_number, "t": t,
        }

    def process(self, detections, frame_info):
        self.count += 1
        frame = frame_info["frame"]
        self.now = frame_info["t"]
        self.finished += [t for t in self.tracks if self.count - t["last"] > self.max_gap]
        self.tracks = [t for t in self.tracks if self.count - t["last"] <= self.max_gap]
        W = frame_info["shape"][1]
        for bike, person in find_riders(detections, self.conf, frame_info["shape"]):
            if bike[0] <= W * 0.01 or bike[2] >= W * 0.99 or bike[3] - bike[1] < 100:
                continue
            tr = self._match(bike)
            if tr is None:
                tr = {"box": bike, "last": self.count, "votes": {"front": 0, "rear": 0},
                      "best_height": 0, "evidence": None, "reported": False, "t": self.now}
                self.tracks.append(tr)
            tr["box"], tr["last"], tr["t"] = bike, self.count, self.now
            facing = read_facing(frame, bike)
            if facing:
                tr["votes"][facing] += 1
                self._keep_evidence(tr, frame, person, frame_info["frame_number"], self.now)
        return []  # reported through take_evidence once the traffic direction is known

    def _facing(self, tr):
        front, rear = tr["votes"]["front"], tr["votes"]["rear"]
        total = front + rear
        if total < self.min_votes or max(front, rear) / total < self.vote_share:
            return None
        return "front" if front > rear else "rear"

    def take_evidence(self, final=False):
        """(clean crop, violation, frame number, t) for each bike now known to be against traffic."""
        everyone = self.tracks + self.finished
        if final:
            self.tracks, self.finished = [], []
        else:
            self.finished = [t for t in self.finished if self.now - t["t"] <= self.history_s]
        known = [(t, self._facing(t)) for t in everyone]
        known = [(t, f) for t, f in known if f]
        out = []
        for tr, facing in known:
            if tr["reported"] or tr["evidence"] is None or not (final or self.now - tr["t"] >= self.settle_s):
                continue
            others = [f for t, f in known if t is not tr]
            against = sum(f != facing for f in others)
            if against >= self.min_others and against / len(others) >= self.majority:
                tr["reported"] = True
                e = tr["evidence"]
                out.append((e["crop"], {"module": self.name, "label": "wrong side", "conf": e["conf"],
                                        "box": e["box"], "person": True, "once": True},
                            e["frame_number"], e["t"]))
        return out
