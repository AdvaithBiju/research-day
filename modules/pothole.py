PROMPTS = ["pothole"]
CONF = 0.30


def _same(a, b):
    """True if box a could be box b a moment later (centre within one box size)."""
    aw, ah = a[2] - a[0], a[3] - a[1]
    bw, bh = b[2] - b[0], b[3] - b[1]
    return (abs((a[0] + a[2]) - (b[0] + b[2])) / 2 <= max(aw, bw)
            and abs((a[1] + a[3]) - (b[1] + b[3])) / 2 <= max(ah, bh))


def _covers(v, d):
    """True if pothole box d is mostly on veto box v (half or more of d's area)."""
    ix = max(0.0, min(v[2], d[2]) - max(v[0], d[0]))
    iy = max(0.0, min(v[3], d[3]) - max(v[1], d[1]))
    return ix * iy >= 0.5 * (d[2] - d[0]) * (d[3] - d[1])


class Module:
    """Boxes come from a model trained on potholes (see config). A pothole is reported only
    once it has been seen on `persist` processed frames in a row: a real pothole stays in
    view while the camera approaches it, while hits on mirrors, road markings or sky
    flicker on and off."""
    name = "pothole"

    def __init__(self, cfg):
        self.conf = cfg.get("conf", CONF)
        self.persist = cfg.get("persist_frames", 3)
        self.bottom = cfg.get("ignore_bottom", 0.95)  # ignore boxes reaching below this share of the height
        self.reset()

    def reset(self):
        self.tracks = []  # dict(box, hits, seen)

    def process(self, detections, frame_info):
        H = frame_info["shape"][0]
        # Boxes touching the bottom edge are our own vehicle (mirror, bonnet, handlebars).
        # A real pothole is logged earlier, while it is still ahead of us.
        dets = [d for d in detections if d["conf"] >= self.conf and d["box"][3] < self.bottom * H]
        # Drop boxes on things YOLOE recognises as not-a-pothole: vehicle roofs, manhole covers, tiles.
        veto = frame_info.get("veto", {}).get(self.name, [])
        dets = [d for d in dets if not any(_covers(v["box"], d["box"]) for v in veto)]
        new_tracks, out = [], []
        for d in dets:
            match = next((t for t in self.tracks if not t["seen"] and _same(t["box"], d["box"])), None)
            hits = match["hits"] + 1 if match else 1
            if match:
                match["seen"] = True
            new_tracks.append({"box": d["box"], "hits": hits, "seen": False})
            if hits >= self.persist:
                out.append({"module": self.name, "label": d["label"], "conf": d["conf"], "box": d["box"]})
        self.tracks = new_tracks  # a pothole missed on one frame starts again
        return out
