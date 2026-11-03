PROMPTS = ["pothole", "road crack"]
CONF = 0.25


class Module:
    name = "pothole"

    def __init__(self, cfg):
        self.conf = cfg.get("conf", CONF)

    def process(self, detections, frame_info):
        return [
            {"module": self.name, "label": d["label"], "conf": d["conf"], "box": d["box"]}
            for d in detections if d["conf"] >= self.conf
        ]
