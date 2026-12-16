"""Reads a source, runs the single-pass detector with frame skipping,
routes detections to modules, writes annotated output + CSV."""
import os
import time

import cv2
import yaml

from core.detector import Detector, TrainedDetector
from core.logger import Logger
from core.utils import draw
from modules import REGISTRY

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def open_writer(path, fps, size):
    """H.264 (browser-playable, needed for Streamlit) via Media Foundation on Windows,
    else mp4v which plays in VLC but not in browsers."""
    if os.name == "nt":
        w = cv2.VideoWriter(path, cv2.CAP_MSMF, cv2.VideoWriter_fourcc(*"avc1"), fps, size)
        if w.isOpened():
            return w
    return cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, size)


def load_config(path="config.yaml", profile=None):
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    if profile:
        if profile not in cfg["profiles"]:
            raise ValueError(f"Unknown profile '{profile}'. Options: {list(cfg['profiles'])}")
        wanted = set(cfg["profiles"][profile])
        for name, m in cfg["modules"].items():
            m["enabled"] = name in wanted
    return cfg


def build_modules(cfg):
    """Returns dict name -> (module_instance, module_cfg) for enabled, active modules."""
    out = {}
    for name, mcfg in cfg["modules"].items():
        if not mcfg.get("enabled"):
            continue
        mod = REGISTRY[name]
        mcfg.setdefault("prompts", mod.PROMPTS)
        mcfg.setdefault("conf", mod.CONF)
        inst = mod.Module(mcfg)
        if getattr(inst, "active", True):
            out[name] = (inst, mcfg)
    if not out:
        raise RuntimeError("No modules enabled. Check config.yaml / --profile.")
    return out


class Pipeline:
    def __init__(self, cfg):
        self.cfg = cfg
        self.modules = build_modules(cfg)
        # Modules with their own trained model (e.g. pothole) skip YOLOE entirely.
        self.trained = []
        for name, (_, mcfg) in self.modules.items():
            if mcfg.get("model"):
                self.trained.append(TrainedDetector(mcfg["model"], name, mcfg["conf"],
                                                    mcfg.get("imgsz", cfg["model"].get("imgsz", 640)),
                                                    cfg["model"].get("device", "auto")))
        own = {d.module for d in self.trained}
        # Garbage needs its own high-resolution pass; everything else shares the main one.
        main = {k: v for k, v in self.modules.items() if k != "garbage" and k not in own}
        # A trained module can list "veto" prompts for YOLOE (e.g. cars, manholes): its boxes
        # that land on one of those are dropped. They ride along in the main pass for free.
        for name in own:
            veto = self.modules[name][1].get("veto_prompts")
            if veto:
                main[name + "_veto"] = (None, {"prompts": veto, "conf": self.modules[name][1].get("veto_conf", 0.3)})
        self.detector = Detector(cfg["model"], main) if main else None
        if "helmet" in self.modules:
            hcfg = self.modules["helmet"][1]
            # Rider crops go to a model trained on helmet / no-helmet motorcyclists.
            self.modules["helmet"][0].head_detector = TrainedDetector(
                hcfg.get("helmet_model", "models/helmet_yolov8n.pt"), "helmet",
                hcfg.get("helmet_model_conf", 0.25), 320, cfg["model"].get("device", "auto"))
            # Second opinion on the head alone (YOLOE), for dark helmets the model calls bare heads.
            self.modules["helmet"][0].head_check = Detector(
                {**cfg["model"], "imgsz": 320},
                {"head": (None, {"prompts": ["helmet", "motorcycle helmet", "hair", "human head", "cap", "face"],
                                 "conf": 0.2})})
            if hcfg.get("half_helmet", True):
                from modules.half_helmet import HelmetType
                self.modules["helmet"][0].helmet_type = HelmetType(
                    "cuda" if self.modules["helmet"][0].head_check.device.startswith("cuda") else "cpu")
        self.trash_detector = None
        self.last_garbage = []
        self.pass_count = 0
        if "garbage" in self.modules:
            g = self.modules["garbage"][1]
            self.hires_every = max(1, int(g.get("hires_every", 5)))
            self.trash_detector = Detector({**cfg["model"], "imgsz": g.get("imgsz", 1280)},
                                           {"garbage": self.modules["garbage"]})
        enc = self.modules.get("encroachment")
        self.polygon = enc[0].polygon if enc else None
        print(f"[pipeline] modules: {list(self.modules)}")

    def _log_evidence(self, logger, final=False):
        """Modules that judge after the fact report using a crop saved earlier."""
        for mod, _ in self.modules.values():
            if hasattr(mod, "take_evidence"):
                for crop, violation, frame_number, t in mod.take_evidence(final):
                    logger.log(crop, [violation], frame_number, t)

    def _process(self, frame, frame_number, t=0.0):
        by_module, inf_ms = self.detector(frame) if self.detector else ({}, 0.0)
        for det in self.trained:
            found, ms = det(frame)
            by_module.update(found)
            inf_ms += ms
        hires = self.trash_detector is not None and self.pass_count % self.hires_every == 0
        self.pass_count += 1
        if hires:
            trash, ms = self.trash_detector(frame)
            by_module.update(trash)
            inf_ms += ms
        info = {"frame_number": frame_number, "shape": frame.shape, "frame": frame, "t": t,
                "veto": {k[:-5]: v for k, v in by_module.items() if k.endswith("_veto")}}
        violations = []
        for name, (mod, _) in self.modules.items():
            if name == "garbage":
                if hires:
                    self.last_garbage = mod.process(by_module.get(name, []), info)
                violations.extend(self.last_garbage)
            else:
                violations.extend(mod.process(by_module.get(name, []), info))
        return violations, inf_ms

    def reset(self):
        """Clear everything carried between frames, so one source can't leak into the next
        (e.g. the last garbage result being re-reported on the next video's first frames)."""
        self.last_garbage = []
        self.pass_count = 0
        for mod, _ in self.modules.values():
            if hasattr(mod, "reset"):
                mod.reset()

    def run(self, source, out_dir="outputs", show=False):
        self.reset()
        os.makedirs(out_dir, exist_ok=True)
        cfg = self.cfg
        logger = Logger(out_dir, source, cfg.get("dedupe_cooldown_s", 5), cfg.get("dedupe_iou", 0.5),
                        cfg.get("snapshot_mode", "crop"), cfg.get("gps", ""),
                        cfg.get("track_gap_s", 1.5), cfg.get("track_match", 1.0),
                        cfg.get("snapshot_padding", 0.3),
                        cfg.get("reid_threshold", 0.42), cfg.get("reid_window_s", 60),
                        cfg.get("blur_threshold", 40))
        src = str(source)
        is_image = os.path.splitext(src)[1].lower() in IMAGE_EXTS
        inf_times = []
        t_start = time.time()
        frames_read = 0
        out_path = None
        cap = writer = None

        try:
            if is_image:
                frame = cv2.imread(src)
                if frame is None:
                    raise FileNotFoundError(f"Cannot read image: {src}")
                frames_read = 1
                violations, inf_ms = self._process(frame, 0)
                inf_times.append(inf_ms)
                logger.log(frame, [v for v in violations if not v.get("ok")], 0, 0.0)
                draw(frame, violations, self.polygon)
                out_path = os.path.join(out_dir, "annotated_" + os.path.basename(src))
                cv2.imwrite(out_path, frame)
            else:
                cap = cv2.VideoCapture(int(src) if src.isdigit() else src)
                if not cap.isOpened():
                    raise RuntimeError(f"Cannot open source: {src}")
                is_live = src.isdigit() or "://" in src
                fps = cap.get(cv2.CAP_PROP_FPS) or 0
                if fps <= 0 or fps > 120:
                    fps = 25.0
                skip = max(1, int(cfg.get("frame_skip", 1)))
                out_path = os.path.join(out_dir, "annotated.mp4")
                last = []
                n = 0
                while True:
                    ok, frame = cap.read()
                    if not ok:
                        break
                    if writer is None:
                        h, w = frame.shape[:2]
                        writer = open_writer(out_path, fps, (w, h))
                    if n % skip == 0:
                        t = time.time() - t_start if is_live else n / fps
                        last, inf_ms = self._process(frame, n, t)
                        inf_times.append(inf_ms)
                        logger.log(frame, [v for v in last if not v.get("ok")], n, t)  # "ok" = allowed, shown only
                        self._log_evidence(logger)
                    # Skipped frames reuse the last annotations.
                    draw(frame, last, self.polygon)
                    writer.write(frame)
                    n += 1
                    frames_read = n
                    if show:
                        cv2.imshow("road_monitor (q to quit)", frame)
                        if cv2.waitKey(1) & 0xFF == ord("q"):
                            break
        except KeyboardInterrupt:
            print("\n[pipeline] interrupted, finalising outputs")
        finally:
            # Release in finally so Ctrl+C on a webcam/stream still leaves a playable video.
            if cap is not None:
                cap.release()
            if writer is not None:
                writer.release()
            if show:
                cv2.destroyAllWindows()
            self._log_evidence(logger, final=True)
            logger.close()

        wall = time.time() - t_start
        stats = {
            "frames_read": frames_read,
            "frames_processed": len(inf_times),
            "avg_inference_ms": sum(inf_times) / len(inf_times) if inf_times else 0.0,
            "pipeline_fps": frames_read / wall if wall > 0 else 0.0,
            "processed_fps": len(inf_times) / wall if wall > 0 else 0.0,
            "wall_s": wall,
        }
        print(f"[stats] frames read {stats['frames_read']}, processed {stats['frames_processed']} "
              f"in {wall:.1f}s | avg inference {stats['avg_inference_ms']:.1f} ms/frame | "
              f"pipeline FPS {stats['pipeline_fps']:.1f} | model FPS {stats['processed_fps']:.1f} | "
              f"violations logged {len(logger.rows)}")
        print(f"[output] {out_path}\n[output] {logger.csv_path}")
        return {"output": out_path, "csv": logger.csv_path, "rows": logger.rows, "stats": stats}
