"""CSV log + snapshots, with per-module IoU/cooldown dedupe."""
import csv
import os
from datetime import datetime

import cv2

from core.utils import iou

FIELDS = ["timestamp", "source", "frame_number", "module", "label", "confidence",
          "x1", "y1", "x2", "y2", "snapshot_path", "gps"]


class Logger:
    def __init__(self, out_dir, source, cooldown_s=5, dedupe_iou=0.5, snapshot_mode="crop", gps=""):
        self.out_dir = out_dir
        self.snap_dir = os.path.join(out_dir, "snapshots")
        os.makedirs(self.snap_dir, exist_ok=True)
        self.source = str(source)
        self.cooldown = cooldown_s
        self.dedupe_iou = dedupe_iou
        self.snapshot_mode = snapshot_mode
        self.gps = gps
        self.recent = []  # (t, module, box)
        self.rows = []
        self.csv_path = os.path.join(out_dir, "detections.csv")
        self._f = open(self.csv_path, "w", newline="", encoding="utf-8")
        self._w = csv.DictWriter(self._f, fieldnames=FIELDS)
        self._w.writeheader()

    def _is_duplicate(self, t, v):
        self.recent = [r for r in self.recent if t - r[0] <= self.cooldown]
        return any(m == v["module"] and iou(b, v["box"]) > self.dedupe_iou for _, m, b in self.recent)

    def log(self, frame, violations, frame_number, t):
        """t = seconds (video time for files, wall time for live streams).
        Must be called on the clean frame, before annotations are drawn."""
        for v in violations:
            if self._is_duplicate(t, v):
                continue
            self.recent.append((t, v["module"], v["box"]))
            x1, y1, x2, y2 = (int(round(c)) for c in v["box"])
            snap = os.path.join(self.snap_dir, f'{frame_number:06d}_{v["module"]}_{len(self.rows):05d}.jpg')
            if self.snapshot_mode == "crop":
                h, w = frame.shape[:2]
                crop = frame[max(0, y1):min(h, y2), max(0, x1):min(w, x2)]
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
        self._f.flush()

    def close(self):
        self._f.close()
