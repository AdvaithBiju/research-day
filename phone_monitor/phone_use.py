"""Phone-use check (research sub-unit of road_monitor, not part of the main pipeline).

Finds a rider on a two-wheeler, finds the phone in front of them, and decides what is on
its screen:
  * Google Maps / navigation  -> allowed
  * anything else (YouTube Shorts, social feed, video, game) -> "distracted" violation
The rule applies whether the vehicle is stopped or moving.

How it works
  1. YOLOE (text prompts) finds "cell phone", "person" and "motorcycle" boxes.
  2. The phone box is smoothed over time and held through short misses.
  3. The phone crop gets two scores: a screen-colour score (dark-mode maps are mostly
     blue/teal) and CLIP zero-shot ("navigation map" vs "other app" prompts). They are
     mixed 65/35 and a short rolling vote turns them into a steady label.

Usage (from the road_monitor folder):
  python phone_monitor/phone_use.py --source video.mp4 --out out_folder
"""
import argparse
import collections
import csv
import os
import sys

import cv2
import numpy as np
import torch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MAP_PROMPTS = [
    "a phone screen showing Google Maps navigation",
    "a smartphone displaying a street map with a blue route line",
    "a phone showing a dark mode map with roads",
]
OTHER_PROMPTS = [
    "a phone screen playing a short video of a person",
    "a phone screen showing YouTube Shorts",
    "a phone screen showing a social media feed",
    "a phone screen showing a mobile game",
    "a phone screen showing photos",
]
YOLO_CLASSES = ["cell phone", "smartphone screen", "person", "motorcycle"]


class ScreenClassifier:
    """CLIP zero-shot: returns P(navigation map) for a phone crop."""

    def __init__(self, device="cpu"):
        import clip
        self.device = device
        self.model, self.prep = clip.load("ViT-B/32", device=device)
        with torch.no_grad():
            t = clip.tokenize(MAP_PROMPTS + OTHER_PROMPTS).to(device)
            e = self.model.encode_text(t).float()
        self.text = e / e.norm(dim=-1, keepdim=True)
        self.n_map = len(MAP_PROMPTS)

    def p_map(self, crop_bgr):
        from PIL import Image
        img = Image.fromarray(cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB))
        with torch.no_grad():
            f = self.model.encode_image(self.prep(img).unsqueeze(0).to(self.device)).float()
        f = f / f.norm(dim=-1, keepdim=True)
        p = (100.0 * f @ self.text.T).softmax(dim=-1)[0].cpu().numpy()
        return float(p[: self.n_map].sum())


def map_colour_score(crop_bgr):
    """0..1: share of the lit screen pixels that are map blue/teal. Navigation maps (dark mode)
    are mostly blue/teal; video and social feeds (faces, skin, white UI) are not."""
    hsv = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    lit = v > 90
    if lit.sum() < 50:
        return 0.5  # nothing lit: no opinion
    blue = lit & (h >= 85) & (h <= 130) & (s > 70)
    share = blue.sum() / lit.sum()
    return float(np.clip((share - 0.10) / 0.30, 0.0, 1.0))


W_COLOUR, W_CLIP = 0.65, 0.35  # colour is the steadier cue on small, blurry screens


def iou(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def screen_brightness(frame, box):
    x1, y1, x2, y2 = map(int, box)
    roi = frame[max(0, y1):y2, max(0, x1):x2]
    if roi.size == 0:
        return 0.0
    return float(cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)[..., 2].mean())


def pick_phone(frame, dets, last):
    """Best phone candidate: prefer boxes that overlap the last phone, then lit screens."""
    cands = [d for d in dets if d["label"] in ("cell phone", "smartphone screen")]
    if not cands:
        return None
    def score(d):
        s = d["conf"] + screen_brightness(frame, d["box"]) / 255.0
        if last is not None:
            s += 1.5 * iou(d["box"], last)
        return s
    return max(cands, key=score)


def find_rider(dets):
    persons = [d for d in dets if d["label"] == "person" and d["conf"] > 0.3]
    bikes = [d for d in dets if d["label"] == "motorcycle" and d["conf"] > 0.2]
    for p in sorted(persons, key=lambda d: -d["conf"]):
        for b in bikes:
            if iou(p["box"], b["box"]) > 0.05:
                return p, b
    return (persons[0] if persons else None), (bikes[0] if bikes else None)


def draw_label(img, text, org, bg, fg=(255, 255, 255), scale=0.8, th=2):
    (w, h), base = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, th)
    x, y = org
    cv2.rectangle(img, (x, y - h - 12), (x + w + 14, y + base - 2), bg, -1)
    cv2.putText(img, text, (x + 7, y - 6), cv2.FONT_HERSHEY_SIMPLEX, scale, fg, th, cv2.LINE_AA)


def banner(img, title, sub, color):
    h, w = img.shape[:2]
    overlay = img.copy()
    cv2.rectangle(overlay, (0, 0), (w, 120), (20, 20, 20), -1)
    cv2.addWeighted(overlay, 0.7, img, 0.3, 0, img)
    cv2.rectangle(img, (0, 0), (14, 120), color, -1)
    cv2.putText(img, title, (36, 55), cv2.FONT_HERSHEY_SIMPLEX, 1.4, color, 3, cv2.LINE_AA)
    cv2.putText(img, sub, (38, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (235, 235, 235), 2, cv2.LINE_AA)


def run(source, out_dir, every=3, vote_len=7, imgsz=960):
    from ultralytics import YOLOE
    os.makedirs(out_dir, exist_ok=True)
    det = YOLOE(os.path.join(ROOT, "yoloe-26s-seg.pt"))
    det.set_classes(YOLO_CLASSES)
    clf = ScreenClassifier()

    cap = cv2.VideoCapture(source)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    if fps <= 0 or fps > 120:
        fps = 30
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    raw_path = os.path.join(out_dir, "_raw.mp4")
    writer = cv2.VideoWriter(raw_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))

    votes = collections.deque(maxlen=vote_len)
    phone_box, phone_age = None, 999
    rider = bike = None
    bike_hist = collections.deque(maxlen=int(fps))
    rows = []
    n = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if n % every == 0:
            r = det.predict(frame, imgsz=imgsz, conf=0.1, verbose=False, agnostic_nms=False)[0]
            dets = [{"label": YOLO_CLASSES[k], "conf": c, "box": b}
                    for b, c, k in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), r.boxes.cls.int().tolist())]
            p, b = find_rider(dets)
            rider = p["box"] if p else rider
            if b:
                bike = b["box"]
                bike_hist.append(((bike[0] + bike[2]) / 2, (bike[1] + bike[3]) / 2, bike[3] - bike[1]))
            ph = pick_phone(frame, dets, phone_box)
            if ph is not None and (phone_box is None or iou(ph["box"], phone_box) > 0.1 or phone_age > fps):
                nb = np.array(ph["box"])
                phone_box = nb if phone_box is None or phone_age > fps else 0.6 * np.array(phone_box) + 0.4 * nb
                phone_age = 0
                x1, y1, x2, y2 = map(int, phone_box)
                pad = int(0.1 * (x2 - x1))
                crop = frame[max(0, y1 - pad):y2 + pad, max(0, x1 - pad):x2 + pad]
                if crop.size:
                    pc = clf.p_map(crop)
                    pcol = map_colour_score(crop)
                    pm = W_COLOUR * pcol + W_CLIP * pc
                    votes.append(pm)
                    rows.append({"frame": n, "time_s": round(n / fps, 2), "p_map": round(pm, 3),
                                 "clip": round(pc, 3), "colour": round(pcol, 3),
                                 "phone_conf": round(ph["conf"], 3)})
        phone_age += 1

        # Vehicle state from the bike box: moving if its centre shifted > 0.6 of its height in ~1 s
        # (lower values read hand-held camera shake as movement).
        moving = False
        if len(bike_hist) >= 3:
            dx = bike_hist[-1][0] - bike_hist[0][0]
            dy = bike_hist[-1][1] - bike_hist[0][1]
            moving = (dx * dx + dy * dy) ** 0.5 > 0.6 * bike_hist[-1][2]
        state = "MOVING" if moving else "STOPPED"

        if rider is not None:
            x1, y1, x2, y2 = map(int, rider)
            cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 200, 0), 2)
            # Keep the tag below the top banner and inside the frame.
            draw_label(frame, f"Rider on two-wheeler ({state.lower()})",
                       (min(max(0, x1), w - 420), max(y1, 175)), (160, 120, 0), scale=0.7)

        visible = phone_box is not None and phone_age <= 2 * fps
        if visible and votes:
            pm = float(np.mean(votes))
            is_map = pm >= 0.5
            x1, y1, x2, y2 = map(int, phone_box)
            col = (60, 200, 60) if is_map else (40, 40, 230)
            cv2.rectangle(frame, (x1, y1), (x2, y2), col, 4)
            app = "Google Maps (navigation)" if is_map else "Non-navigation app (video)"
            conf = pm if is_map else 1 - pm
            draw_label(frame, f"PHONE: {app} {conf:.0%}", (x1, y2 + 44), col, scale=0.8)
            if is_map:
                banner(frame, "OK - NAVIGATION IN USE",
                       f"Rider is using Google Maps | vehicle {state.lower()} | allowed", (60, 200, 60))
            else:
                banner(frame, "VIOLATION - DISTRACTED RIDER",
                       f"Phone shows a non-navigation app | vehicle {state.lower()} | not allowed", (40, 40, 230))
        else:
            banner(frame, "SCANNING...", "Looking for rider and phone screen", (200, 200, 200))

        cv2.putText(frame, "Road Monitor | Phone-use sub-unit (research)", (w - 640, h - 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2, cv2.LINE_AA)
        writer.write(frame)
        n += 1
    cap.release()
    writer.release()

    out_path = os.path.join(out_dir, "annotated.mp4")
    os.system(f'ffmpeg -v error -y -i "{raw_path}" -c:v libx264 -crf 20 -pix_fmt yuv420p "{out_path}"')
    if os.path.exists(out_path):
        os.remove(raw_path)
    with open(os.path.join(out_dir, "screen_scores.csv"), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=["frame", "time_s", "p_map", "clip", "colour", "phone_conf"])
        wr.writeheader()
        wr.writerows(rows)
    mean = np.mean([r["p_map"] for r in rows]) if rows else float("nan")
    print(f"[phone] frames {n}, screen checks {len(rows)}, mean P(map) {mean:.2f} -> {out_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Phone-use (distracted rider) check")
    ap.add_argument("--source", required=True)
    ap.add_argument("--out", default="outputs/phone_use")
    ap.add_argument("--every", type=int, default=3, help="run detection every Nth frame")
    a = ap.parse_args()
    sys.exit(run(a.source, a.out, a.every))
