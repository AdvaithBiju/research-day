"""CSV log + snapshots, with per-module IoU/cooldown dedupe."""
import csv
import html
import math
import os
import re
from datetime import datetime
from urllib.parse import quote

import cv2

from core.utils import iou

FIELDS = ["timestamp", "source", "frame_number", "module", "label", "confidence",
          "x1", "y1", "x2", "y2", "snapshot_path", "gps"]

REPORT_PAGE = """<!doctype html>
<meta charset="utf-8">
<title>Detections</title>
<style>
body {{ font-family: sans-serif; margin: 16px; }}
table {{ border-collapse: collapse; }}
th, td {{ border: 1px solid #ccc; padding: 8px; text-align: left; vertical-align: middle; }}
img {{ height: 400px; width: auto; display: block; }}
</style>
<table>
<tr><th>Timestamp</th><th>Video source</th><th>Offence</th><th>GPS</th><th>Image</th></tr>
{rows}
</table>
"""


def format_video_time(seconds):
    minutes, secs = divmod(seconds, 60)
    return f"{int(minutes):02d}:{secs:05.2f}"


def display_source(source):
    """File name for files; live URLs lose any user:password."""
    source = str(source)
    if "://" in source:
        return re.sub(r"//[^/@]+@", "//", source)
    return os.path.basename(source) or source


def write_report(path, entries):
    """entries = (timestamp, source, offence, gps, snapshot file name inside snapshots/)."""
    rows = "\n".join(
        f'<tr><td>{html.escape(ts)}</td><td>{html.escape(src)}</td><td>{html.escape(offence)}</td>'
        f'<td>{html.escape(gps)}</td><td><img src="snapshots/{quote(name)}" alt="detection"></td></tr>'
        for ts, src, offence, gps, name in entries
    )
    with open(path, "w", encoding="utf-8") as f:
        f.write(REPORT_PAGE.format(rows=rows))


class Logger:
    def __init__(self, out_dir, source, cooldown_s=5, dedupe_iou=0.5, snapshot_mode="crop", gps="",
                 track_gap_s=1.5, track_match=1.0, snapshot_padding=0.3,
                 reid_threshold=0.42, reid_window_s=60, blur_threshold=40):
        self.out_dir = out_dir
        self.snap_dir = os.path.join(out_dir, "snapshots")
        os.makedirs(self.snap_dir, exist_ok=True)
        self.source = str(source)
        self.cooldown = cooldown_s
        self.dedupe_iou = dedupe_iou
        self.snapshot_mode = snapshot_mode
        self.snapshot_padding = snapshot_padding
        self.blur_threshold = blur_threshold
        self.reid_threshold = reid_threshold
        self.reid_window = reid_window_s
        self.people = []  # dict(module, t, hist), one per logged person
        self.gps = gps or "not there"
        self.track_gap = track_gap_s
        self.track_match = track_match
        self.tracks = []  # dict(module, box, t), one per object currently being followed
        self.recent = []  # (t, module, box)
        self.rows = []
        self.is_live = self.source.isdigit() or "://" in self.source
        self.report_entries = []
        self.report_path = os.path.join(out_dir, "report.html")
        self.csv_path = os.path.join(out_dir, "detections.csv")
        self._f = open(self.csv_path, "w", newline="", encoding="utf-8")
        self._w = csv.DictWriter(self._f, fieldnames=FIELDS)
        self._w.writeheader()

    def _is_duplicate(self, t, v):
        self.recent = [r for r in self.recent if t - r[0] <= self.cooldown]
        return any(m == v["module"] and iou(b, v["box"]) > self.dedupe_iou for _, m, b in self.recent)

    def _is_tracked(self, t, v):
        """True if v continues an object already logged: same module, similar width and
        centre within track_match box-widths. Registers v as a new object otherwise."""
        self.tracks = [tr for tr in self.tracks if t - tr["t"] <= self.track_gap]
        x1, y1, x2, y2 = v["box"]
        w, cx, cy = x2 - x1, (x1 + x2) / 2, (y1 + y2) / 2
        best, best_dist = None, None
        for tr in self.tracks:
            if tr["module"] != v["module"] or tr["t"] == t:  # t equal: already matched in this frame
                continue
            bx1, by1, bx2, by2 = tr["box"]
            bw = bx2 - bx1
            if not 0.5 <= w / max(bw, 1) <= 2:
                continue
            dist = math.hypot(cx - (bx1 + bx2) / 2, cy - (by1 + by2) / 2)
            if dist <= self.track_match * max(w, bw) and (best is None or dist < best_dist):
                best, best_dist = tr, dist
        if best is None:
            self.tracks.append({"module": v["module"], "box": v["box"], "t": t})
            return False
        best["box"], best["t"] = v["box"], t
        return True

    def _is_blurry(self, frame, box):
        x1, y1, x2, y2 = (int(round(c)) for c in box)
        crop = frame[max(0, y1):max(0, y2), max(0, x1):max(0, x2)]
        if not crop.size:
            return True
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        scale = 256 / gray.shape[0]  # same size for every crop so scores are comparable
        gray = cv2.resize(gray, (max(8, int(gray.shape[1] * scale)), 256))
        return cv2.Laplacian(gray, cv2.CV_64F).var() < self.blur_threshold

    def _is_known_person(self, frame, t, v):
        """True if someone with matching clothing was already logged for this offence.
        Compares the torso colour, and registers v as a new person otherwise."""
        x1, y1, x2, y2 = (int(round(c)) for c in v["box"])
        w, h = x2 - x1, y2 - y1
        torso = frame[max(0, y1 + int(0.15 * h)):max(0, y1 + int(0.5 * h)),
                      max(0, x1 + int(0.25 * w)):max(0, x2 - int(0.25 * w))]
        if not torso.size:
            return False
        hsv = cv2.cvtColor(torso, cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1], None, [16, 8], [0, 180, 0, 256])
        cv2.normalize(hist, hist, 1, 0, cv2.NORM_L1)
        self.people = [p for p in self.people if t - p["t"] <= self.reid_window]
        for p in self.people:
            if (p["module"] == v["module"] and p["t"] != t  # two people in one frame are different
                    and cv2.compareHist(p["hist"], hist, cv2.HISTCMP_BHATTACHARYYA) < self.reid_threshold):
                return True
        self.people.append({"module": v["module"], "t": t, "hist": hist})
        return False

    def log(self, frame, violations, frame_number, t):
        """t = seconds (video time for files, wall time for live streams).
        Must be called on the clean frame, before annotations are drawn."""
        for v in violations:
            # People only: road surfaces (potholes, puddles) are smooth and always scored as blurry.
            # Not registered, so a sharper frame can still log it.
            if v.get("person") and not v.get("once") and self._is_blurry(frame, v["box"]):
                continue
            if not v.get("once"):  # "once": already decided as one object, box is relative to a saved crop
                tracked = self._is_tracked(t, v)
                if tracked or self._is_duplicate(t, v):
                    continue
            if v.get("person") and self._is_known_person(frame, t, v):
                continue
            self.recent.append((t, v["module"], v["box"]))
            x1, y1, x2, y2 = (int(round(c)) for c in v["box"])
            snap = os.path.join(self.snap_dir, f'{frame_number:06d}_{v["module"]}_{len(self.rows):05d}.jpg')
            if self.snapshot_mode == "crop":
                h, w = frame.shape[:2]
                pad = int(self.snapshot_padding * max(x2 - x1, y2 - y1))  # margin on every side
                crop = frame[max(0, y1 - pad):min(h, y2 + pad), max(0, x1 - pad):min(w, x2 + pad)]
                cv2.imwrite(snap, crop if crop.size else frame)
            else:
                cv2.imwrite(snap, frame)
            row = {
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "source": self.source, "frame_number": frame_number,
                "module": v["module"], "label": v["label"], "confidence": round(v["conf"], 3),
                "x1": x1, "y1": y1, "x2": x2, "y2": y2,
                "snapshot_path": snap, "gps": self.gps,
            }
            self._w.writerow(row)
            self.rows.append(row)
            when = row["timestamp"].replace("T", " ") if self.is_live else format_video_time(t)
            self.report_entries.append((when, display_source(self.source), v["label"], self.gps,
                                        os.path.basename(snap)))
        self._f.flush()

    def close(self):
        self._f.close()
        write_report(self.report_path, self.report_entries)
