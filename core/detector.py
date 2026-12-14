"""Loads YOLOE once, sets all enabled prompts once, runs one forward pass per frame."""
import os
import time

import torch
from ultralytics import YOLOE


def pick_device(cfg_device):
    if cfg_device in (None, "", "auto"):
        return "cuda:0" if torch.cuda.is_available() else "cpu"
    return cfg_device


class Detector:
    def __init__(self, model_cfg, modules):
        """modules: dict name -> (module, module_cfg) for ENABLED modules only."""
        self.device = pick_device(model_cfg.get("device", "auto"))
        self.half = self.device.startswith("cuda") or self.device.isdigit()
        self.imgsz = model_cfg.get("imgsz", 640)
        if self.device == "cpu":
            torch.set_num_threads(os.cpu_count() or 4)

        self.model_name = model_cfg["path"]
        try:
            self.model = YOLOE(self.model_name)
        except Exception as e:
            fb = model_cfg.get("fallback_path", "yoloe-11s-seg.pt")
            print(f"[detector] WARNING: could not load {self.model_name} ({e}); falling back to {fb}")
            self.model_name = fb
            self.model = YOLOE(fb)

        # Collect prompts from enabled modules. A prompt shared by two modules
        # (e.g. "parked motorcycle" vs "motorcycle") is only embedded once and
        # routed to every module that asked for it.
        self.class_names = []
        self.owners = []  # class index -> list of module names
        for name, (_, mcfg) in modules.items():
            for p in mcfg["prompts"]:
                if p in self.class_names:
                    self.owners[self.class_names.index(p)].append(name)
                else:
                    self.class_names.append(p)
                    self.owners.append([name])

        # Text embeddings are computed here, once, never per frame.
        t = time.time()
        self.model.set_classes(self.class_names)
        print(f"[detector] {self.model_name} on {self.device} (half={self.half}), "
              f"{len(self.class_names)} prompts embedded in {time.time() - t:.1f}s")

        # Lowest threshold among modules; each module filters with its own conf.
        self.min_conf = min(mcfg.get("min_conf", mcfg["conf"]) for _, mcfg in modules.values())

    def __call__(self, frame):
        """Returns (detections_by_module, inference_ms).
        detection: dict(label, conf, box[x1,y1,x2,y2]) in original frame pixels."""
        r = self.model.predict(
            frame, imgsz=self.imgsz, conf=self.min_conf, device=self.device,
            quantize=16 if self.half else None, verbose=False, retina_masks=False,
            agnostic_nms=False,  # YOLOE defaults to class-agnostic NMS; keep overlapping person/helmet/bike boxes
        )[0]
        by_module = {}
        b = r.boxes
        if b is not None and len(b):
            xyxy = b.xyxy.cpu().numpy()
            confs = b.conf.cpu().numpy()
            clss = b.cls.cpu().numpy().astype(int)
            for box, c, k in zip(xyxy, confs, clss):
                det = {"label": self.class_names[k], "conf": float(c), "box": box.tolist()}
                for owner in self.owners[k]:
                    by_module.setdefault(owner, []).append(det)
        return by_module, r.speed.get("inference", 0.0)


class TrainedDetector:
    """A YOLO model already trained for one job (e.g. potholes), used where YOLOE's text
    prompts fail. Same output format as Detector: ({module: [detections]}, inference_ms)."""

    def __init__(self, path, module, conf, imgsz=640, device="auto"):
        from ultralytics import YOLO
        self.device = pick_device(device)
        self.model = YOLO(path)
        self.module, self.conf, self.imgsz = module, conf, imgsz
        print(f"[detector] {path} on {self.device} for {module}, classes {list(self.model.names.values())}")

    def __call__(self, frame):
        r = self.model.predict(frame, imgsz=self.imgsz, conf=self.conf, device=self.device,
                               verbose=False, retina_masks=False)[0]
        dets = []
        if r.boxes is not None and len(r.boxes):
            for box, c, k in zip(r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy(),
                                 r.boxes.cls.cpu().numpy().astype(int)):
                dets.append({"label": str(self.model.names[k]).lower(), "conf": float(c), "box": box.tolist()})
        return {self.module: dets}, r.speed.get("inference", 0.0)
