from core.utils import iou

PROMPTS = ["plastic bag", "trash bag", "pile of garbage", "garbage pile", "litter on road"]
CONF = 0.15


class Module:
    """Reports garbage only once it has stayed in roughly the same place for
    `persist_frames` processed frames, so a bag being carried is ignored."""
    name = "garbage"

    def __init__(self, cfg):
        self.conf = cfg.get("conf", CONF)
        self.persist = cfg.get("persist_frames", 5)
        self.match_iou = cfg.get("match_iou", 0.3)
        self.tracks = []  # dicts: box, count, missed

    def process(self, detections, frame_info):
        dets = [d for d in detections if d["conf"] >= self.conf]
        matched = set()
        for d in dets:
            best, best_iou = None, self.match_iou
            for i, t in enumerate(self.tracks):
                if i in matched:
                    continue
                v = iou(d["box"], t["box"])
                if v >= best_iou:
                    best, best_iou = i, v
            if best is None:
                self.tracks.append({"box": d["box"], "count": 1, "missed": 0, "det": d})
                matched.add(len(self.tracks) - 1)
            else:
                t = self.tracks[best]
                t.update(box=d["box"], count=t["count"] + 1, missed=0, det=d)
                matched.add(best)

        # Allow one missed processed frame before a track is dropped.
        for i, t in enumerate(self.tracks):
            if i not in matched:
                t["missed"] += 1
        self.tracks = [t for t in self.tracks if t["missed"] <= 1]

        return [
            {"module": self.name, "label": t["det"]["label"], "conf": t["det"]["conf"], "box": t["box"]}
            for t in self.tracks if t["missed"] == 0 and t["count"] >= self.persist
        ]
