"""Wrong-side driving from real movement, not from guessing which way a vehicle faces.

Every vehicle is followed across frames. Camera motion is measured from the background:
  * Fixed camera (CCTV, or a hand-held phone that only shakes or pans): the shake/pan is
    subtracted, then each vehicle's direction of travel is compared with the other vehicles
    in the SAME lane (vehicles travelling along roughly the same line). Going against most
    of them = wrong side. Two-way roads work because the other direction is a different lane.
  * Moving camera (dashcam / phone on a vehicle): a vehicle that comes towards us quickly
    (its box grows fast) on the side that most oncoming traffic in the video does NOT use.
"""
import math

import cv2
import numpy as np

from core.utils import find_riders

PROMPTS = ["motorcycle", "person", "bicycle", "bicycle rickshaw", "tricycle", "car", "bus", "truck"]
CONF = 0.25
VEHICLES = {"motorcycle", "car", "bus", "truck"}
FLOW_W = 320  # background motion is measured on a frame this wide


def _iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter + 1e-9)


class Module:
    name = "wrong_side"

    def __init__(self, cfg):
        self.conf = cfg.get("conf", CONF)
        self.min_points = cfg.get("min_points", 5)         # sightings a vehicle needs before it is judged
        self.min_travel = cfg.get("min_travel", 1.5)       # must move this many box heights (fixed camera)
        self.min_others = cfg.get("min_others", 4)         # same-lane vehicles needed to know the lane's direction
        self.majority = cfg.get("majority", 0.85)          # share of those that must go the other way
        self.lane_width = cfg.get("lane_width", 1.5)
        self.min_straight = cfg.get("min_straight", 0.85)  # path must be this straight (1 = a line); skips turns       # "same lane" = within this many vehicle widths of its line
        self.approach_rate = cfg.get("approach_rate", 0.5)  # moving camera: box must grow ~65%/s (oncoming speed)
        self.max_gap = cfg.get("max_gap", 6)               # processed frames a vehicle can vanish and still be the same
        self.settle_s = cfg.get("settle_s", 20)            # live: wait this long after a vehicle leaves before judging
        self.history_s = cfg.get("history_s", 120)         # live: how far back the lane directions are remembered
        self.reset()

    def reset(self):
        """Forget everything from the previous source."""
        self.tracks, self.finished = [], []
        self.count, self.now = 0, 0.0
        self.prev_gray, self.offset = None, np.zeros(2)  # cumulative camera shift, full-frame pixels
        self.moving_votes = [0, 0]                       # processed frames judged [fixed, moving]

    # ---------- camera motion ----------

    def _camera_motion(self, frame, boxes):
        """Returns True if the camera itself is travelling (radial background flow).
        Shake/pan (one shift for the whole picture) is added to self.offset instead."""
        H, W = frame.shape[:2]
        s = FLOW_W / W
        gray = cv2.cvtColor(cv2.resize(frame, (FLOW_W, int(H * s))), cv2.COLOR_BGR2GRAY)
        prev, self.prev_gray = self.prev_gray, gray
        if prev is None:
            return False
        mask = np.full(gray.shape, 255, np.uint8)
        for b in boxes:  # vehicles move on their own; measure only the background
            x1, y1, x2, y2 = (int(c * s) for c in b)
            mask[max(0, y1):y2, max(0, x1):x2] = 0
        pts = cv2.goodFeaturesToTrack(prev, 200, 0.01, 7, mask=mask)
        if pts is None or len(pts) < 15:
            return False
        nxt, ok, _ = cv2.calcOpticalFlowPyrLK(prev, gray, pts, None)
        flow = (nxt - pts).reshape(-1, 2)[ok.ravel() == 1]
        if len(flow) < 15:
            return False
        shift = np.median(flow, axis=0)
        spread = np.percentile(np.linalg.norm(flow - shift, axis=1), 75)
        moving = spread > 0.006 * FLOW_W  # forward motion spreads points apart; shake moves them together
        if not moving:
            self.offset += shift / s
        return moving

    # ---------- tracking ----------

    def _match(self, det):
        best, best_score = None, 0.0
        for tr in self.tracks:
            if tr["last"] == self.count or tr["kind"] != det["kind"]:
                continue
            b = tr["box"]
            score = _iou(b, det["box"])
            if score < 0.1:  # fast or skipped frames: allow a centre jump of one box width
                bw = b[2] - b[0]
                d = math.hypot((b[0] + b[2] - det["box"][0] - det["box"][2]) / 2,
                               (b[1] + b[3] - det["box"][1] - det["box"][3]) / 2)
                score = 0.05 if d <= bw else 0.0
            if score > best_score:
                best, best_score = tr, score
        return best

    def _keep_evidence(self, tr, frame, box, conf, frame_number):
        x1, y1, x2, y2 = (int(c) for c in box)
        size = (x2 - x1) * (y2 - y1)
        if size <= tr["best_size"]:
            return
        H, W = frame.shape[:2]
        pad = int(0.4 * max(x2 - x1, y2 - y1))
        left, top = max(0, x1 - pad), max(0, y1 - pad)
        tr["best_size"] = size
        tr["evidence"] = {"crop": frame[top:min(H, y2 + pad), left:min(W, x2 + pad)].copy(),
                          "box": [x1 - left, y1 - top, x2 - left, y2 - top],
                          "conf": conf, "frame_number": frame_number, "t": self.now}

    def process(self, detections, frame_info):
        self.count += 1
        frame, self.now = frame_info["frame"], frame_info["t"]
        H, W = frame_info["shape"][:2]
        vehicles = [d for d in detections if d["label"] in VEHICLES and d["conf"] >= self.conf]
        moving = self._camera_motion(frame, [d["box"] for d in vehicles])
        self.moving_votes[moving] += 1

        gone = [t for t in self.tracks if self.count - t["last"] > self.max_gap]
        self.finished += gone
        self.tracks = [t for t in self.tracks if self.count - t["last"] <= self.max_gap]

        rider_bikes = [b for b, _ in find_riders(detections, self.conf, frame_info["shape"])]
        for d in vehicles:
            x1, y1, x2, y2 = d["box"]
            if x1 <= 0.01 * W or x2 >= 0.99 * W:
                continue  # half out of frame: position is unreliable
            if d["label"] == "motorcycle" and not any(_iou(d["box"], b) > 0.5 for b in rider_bikes):
                continue  # parked or riderless bike
            if d["label"] == "motorcycle" and y2 >= 0.97 * H and x2 - x1 >= 0.3 * W:
                continue  # our own handlebars
            det = {"kind": d["label"], "box": d["box"]}
            tr = self._match(det)
            if tr is None:
                tr = {"kind": d["label"], "points": [], "best_size": 0, "evidence": None,
                      "reported": False, "moving": [0, 0]}
                self.tracks.append(tr)
            tr["box"], tr["last"], tr["t"] = d["box"], self.count, self.now
            tr["moving"][moving] += 1
            # Bottom-centre (where it touches the road), with camera shake/pan removed.
            tr["points"].append((self.now, (x1 + x2) / 2 - self.offset[0], y2 - self.offset[1],
                                 x2 - x1, y2 - y1, W))
            self._keep_evidence(tr, frame, d["box"], d["conf"], frame_info["frame_number"])
        return []  # reported through take_evidence once the vehicle can be judged

    # ---------- judging ----------

    @staticmethod
    def _summary(tr):
        p = tr["points"]
        n = max(1, len(p) // 3)  # average the first and last thirds to smooth out box jitter
        a = np.mean([q[1:5] for q in p[:n]], axis=0)
        b = np.mean([q[1:5] for q in p[-n:]], axis=0)
        pts = np.array([q[1:3] for q in p])
        if len(pts) >= 5:  # smooth box jitter, or it makes every path look wiggly
            k = np.ones(3) / 3
            pts = np.stack([np.convolve(pts[:, i], k, mode="valid") for i in (0, 1)], axis=1)
        path = float(np.sum(np.linalg.norm(np.diff(pts, axis=0), axis=1))) if len(pts) > 1 else 0.0
        return {"start": a[:2], "end": b[:2], "mid": np.mean([q[1:3] for q in p], axis=0),
                "straight": float(np.linalg.norm(b[:2] - a[:2])) / max(path, 1e-6),
                "w": np.mean([q[3] for q in p]), "h": np.mean([q[4] for q in p]),
                "h0": a[3], "h1": b[3], "dt": max(1e-3, p[-1][0] - p[0][0]), "W": p[-1][5],
                "x_end": p[-1][1]}

    def _fixed_verdict(self, tr, s, others):
        v = s["end"] - s["start"]
        if np.linalg.norm(v) < self.min_travel * s["h"] or s["straight"] < self.min_straight:
            return False  # parked, or turning (turns at a junction cross other lanes legally)
        d = v / np.linalg.norm(v)
        same = against = 0
        for o in others:
            ov = o["end"] - o["start"]
            if np.linalg.norm(ov) < self.min_travel * o["h"] or o["straight"] < self.min_straight:
                continue
            od = ov / np.linalg.norm(ov)
            # Same lane: this vehicle's path lies close to the other vehicle's line of travel,
            # and within the stretch the other vehicle actually drove (not a far-away road).
            rel = s["mid"] - o["start"]
            lateral = abs(rel[0] * od[1] - rel[1] * od[0])
            along = float(np.dot(rel, od)) / np.linalg.norm(ov)
            # Measured in box heights: a bus seen side-on is very wide, which made "same lane" huge.
            if lateral > self.lane_width * min(s["h"], o["h"]) or not -0.3 <= along <= 1.3:
                continue
            c = float(np.dot(d, od))
            if c > 0.5:
                same += 1
            elif c < -0.5:
                against += 1
        total = same + against
        return against >= self.min_others and against / total >= self.majority

    def _approach_side(self, s):
        """'left' / 'right' for a vehicle coming at us at oncoming speed, else None."""
        rate = math.log(max(s["h1"], 1) / max(s["h0"], 1)) / s["dt"]
        if rate < self.approach_rate:
            return None
        if s["x_end"] < 0.45 * s["W"]:
            return "left"
        if s["x_end"] > 0.55 * s["W"]:
            return "right"
        return None

    def _moving_verdict(self, s, others):
        """Wrong side = oncoming on the side that most oncoming traffic in this video does NOT use.
        The legal side is learned from the traffic, not assumed (left in India, right in France)."""
        side = self._approach_side(s)
        if side is None:
            return False
        sides = [x for x in (self._approach_side(o) for o in others) if x]
        against = sum(x != side for x in sides)
        return against >= self.min_others and against / len(sides) >= self.majority

    def take_evidence(self, final=False):
        """(clean crop, violation, frame number, t) for each vehicle judged to be on the wrong side."""
        everyone = self.tracks + self.finished
        if final:
            self.tracks, self.finished = [], []
        else:
            self.finished = [t for t in self.finished if self.now - t["t"] <= self.history_s]
        ready = [t for t in everyone if len(t["points"]) >= self.min_points]
        summaries = {id(t): self._summary(t) for t in ready}
        active = {id(t) for t in self.tracks}
        out = []
        for tr in ready:
            if tr["reported"] or tr["evidence"] is None or id(tr) in active:
                continue
            if not (final or self.now - tr["t"] >= self.settle_s):
                continue
            s = summaries[id(tr)]
            camera_moving = tr["moving"][1] > tr["moving"][0]
            if camera_moving:
                others = [summaries[id(o)] for o in ready if o is not tr and o["moving"][1] > o["moving"][0]]
                wrong = self._moving_verdict(s, others)
            else:
                others = [summaries[id(o)] for o in ready if o is not tr and o["moving"][1] <= o["moving"][0]]
                wrong = self._fixed_verdict(tr, s, others)
            if wrong:
                tr["reported"] = True
                e = tr["evidence"]
                out.append((e["crop"], {"module": self.name, "label": f"wrong side ({tr['kind']})",
                                        "conf": e["conf"], "box": e["box"], "once": True,
                                        "person": tr["kind"] == "motorcycle"},
                            e["frame_number"], e["t"]))
        return out
