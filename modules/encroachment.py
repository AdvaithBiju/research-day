from core.utils import point_in_polygon

PROMPTS = ["street vendor cart", "parked car", "parked motorcycle", "shop stall"]
CONF = 0.3


class Module:
    """Flags an object whose bottom-centre point is inside the no-go polygon.
    Meant for fixed CCTV. Without a polygon the module stays off."""
    name = "encroachment"

    def __init__(self, cfg):
        self.conf = cfg.get("conf", CONF)
        self.polygon = cfg.get("polygon") or []
        self.active = len(self.polygon) >= 3
        if not self.active:
            print("[encroachment] WARNING: no polygon set in config.yaml, module is OFF")

    def process(self, detections, frame_info):
        if not self.active:
            return []
        out = []
        for d in detections:
            if d["conf"] < self.conf:
                continue
            x1, _, x2, y2 = d["box"]
            if point_in_polygon(((x1 + x2) / 2, y2), self.polygon):
                out.append({"module": self.name, "label": d["label"], "conf": d["conf"], "box": d["box"]})
        return out
