# Road Monitoring Detection (zero-shot prototype)

Detects potholes, garbage dumping, riders without helmets and encroachment in images, video files, webcams and phone/IP-camera streams. Uses **YOLOE-26s** with text prompts, so no custom training is needed.

One model and one forward pass per frame. The detections are then routed to four rule modules:

```
frame -> YOLOE-26s (all enabled prompts, one pass) -> detections -> pothole / garbage / helmet / encroachment
```

Prompts from enabled modules are embedded **once** at startup. A prompt shared by two modules is embedded once and routed to both.

## Install (Windows, tested with Python 3.10)

```bash
cd road_monitor
py -3.10 -m venv .venv
.venv\Scripts\activate

# CPU only:
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
# OR NVIDIA GPU (CUDA 12.x):
# pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126

pip install -r requirements.txt

# Trained models for potholes and helmets (not in git, ~12 MB):
mkdir models
curl -L -o models/pothole_yolo11.pt https://huggingface.co/SPatel02/pothole-detection-yolo11/resolve/main/best.pt
curl -L -o models/helmet_yolov8n.pt https://huggingface.co/Ganesh-Nadkarni/helmet-detection-yolov8/resolve/main/helmet_yolov8n.pt
```

The first run downloads `yoloe-26s-seg.pt` (~30 MB) and the MobileCLIP text encoder `mobileclip2_b.ts` (~240 MB) into this folder. **Do one run before the demo** so nothing downloads live. `run.py` and `app.py` always switch to this folder, so the files are reused.

Python 3.14 is not recommended (PyTorch wheels lag behind). Use 3.10–3.12.

## Run (CLI)

```bash
# images / videos
python run.py --source samples/rider2.jpg      --profile dashcam --out outputs/
python run.py --source samples/street.mp4      --profile cctv    --out outputs/
python run.py --source samples/garbage_static.mp4 --profile phone --out outputs/

# webcam (add --show for a live window, press q to stop; Ctrl+C also stops cleanly)
python run.py --source 0 --profile dashcam --show

# phone camera via an IP camera app (e.g. "IP Webcam" on Android), same Wi-Fi
python run.py --source http://<phone-ip>:8080/video --profile phone --show

# RTSP CCTV
python run.py --source rtsp://user:pass@<ip>:554/stream --profile cctv
```

| Profile | Modules |
|---|---|
| `dashcam` | pothole, helmet |
| `cctv` | garbage, encroachment, helmet |
| `phone` | pothole, garbage |

Without `--profile`, the `enabled:` flags in `config.yaml` are used.

At the end of every run the CLI prints frames read and processed, average inference ms/frame, pipeline FPS and model FPS.

### Outputs (in `--out`)
- `annotated_<name>.jpg` or `annotated.mp4`: boxes with module, label and confidence, one colour per module (pothole red, garbage orange, helmet magenta, encroachment cyan). Skipped frames reuse the last annotations.
- `detections.csv`: `timestamp, source, frame_number, module, label, confidence, x1, y1, x2, y2, snapshot_path, gps`
- `snapshots/`: one JPG per logged violation (`snapshot_mode: crop` or `full`).

A matching box (same module, IoU > `dedupe_iou`) is not logged again within `dedupe_cooldown_s` seconds. Cooldown uses video time for files and wall-clock time for live sources.

## Run (Streamlit)

```bash
streamlit run app.py
```
Upload an image or video, pick a profile and click **Run**. The page shows the annotated result, the detections table and CSV/video download buttons. The model is loaded once per profile and cached.

## Configuration (`config.yaml`)

- `model.path`: `yoloe-26s-seg.pt` (falls back to `yoloe-11s-seg.pt` automatically if it fails to load).
- `model.device`: `auto` picks CUDA with FP16 if available, else CPU.
- `model.imgsz` (640), `frame_skip` (3 = run the model on every 3rd frame).

### Changing prompts and thresholds
Each module has `prompts:` and `conf:` in `config.yaml`. Edit and re-run, and the new prompts are embedded at startup. Tips from testing:
- **Wording matters a lot.** For garbage, `"plastic bag"` scored 0.58 where `"trash bag"` scored 0.16 and `"garbage"`/`"rubbish"`/`"waste"` found nothing on the same image.
- **Distractor prompts help.** The helmet module also prompts `"bicycle"` (and ignores it) so bicycles stop being labelled "motorcycle".
- Test new prompts on a few of your own frames before the demo.

### Setting the encroachment polygon
Encroachment is **off unless a polygon is set** (a warning is printed). It is meant for a fixed CCTV view:
1. Grab a frame from the camera and open it in Paint or any image viewer that shows pixel coordinates.
2. Click around the no-go zone (footpath, no-parking area) and note the corners.
3. Put them in `config.yaml` in pixel coordinates of the **original** frame:
   ```yaml
   encroachment:
     polygon: [[100, 400], [600, 400], [600, 720], [100, 720]]
   ```
An object is flagged when the bottom-centre of its box (where it touches the ground) is inside the polygon. The polygon is drawn on the output.

### Module rules
Every rule on top of the YOLOE detections, why it exists, and a log of reported false detections are in [docs/RULES.md](docs/RULES.md). Add to its mistakes log whenever a wrong detection is found.

## Performance (measured on this laptop: 8-thread CPU, no GPU)

| Test | Result |
|---|---|
| YOLOE-26s, 640px, CPU | ~400–550 ms/frame inference (~2 model FPS) |
| `street.mp4` 768×432, 647 frames, cctv profile, frame_skip 3 | 6.4–6.8 pipeline FPS, ~400 ms inference |
| same video, dashcam profile | 8.9 pipeline FPS, ~315 ms inference |
| YOLOE-26n, 640px, CPU | ~250 ms/frame (about 2× faster, less accurate) |
| YOLOE-26m, 640px, CPU | ~1.2 s/frame (better on potholes, see below) |

On CPU, live webcam runs at a few FPS. To go faster on CPU, set `model.path: yoloe-26n-seg.pt`, `imgsz: 480` or raise `frame_skip`. An NVIDIA GPU (auto-detected, FP16) is the real fix. An OpenVINO export was tried and was *slower* on this machine, so it is not used.

## Known limitations

- **Zero-shot potholes are weak.** On 5 real pothole photos, YOLOE-26s with text prompts found potholes in 2 (scores 0.12–0.17), so `conf` was first set to 0.12, but that let through false hits (an oil stain, bike mirrors) at 13–26%. It is now `conf: 0.40`, which drops those at the cost of missing faint real potholes. YOLOE-26m found 4 of 5 but is 2.5× slower; switch `model.path` to `yoloe-26m-seg.pt` if accuracy matters more than speed. A visual prompt (embedding a reference pothole crop) was tried and did not help on unseen images.
- **Garbage**: works on distinct bags and piles. A whole field of mixed waste scores very low (no clear object boundary).
- **Encroachment can't tell parked from moving.** `"parked car"` matches any car, and a car *driving* through the polygon is flagged on several frames (the IoU dedupe can't match a box that keeps moving). Fine for a fixed camera on a footpath. Real parked-vs-moving needs tracking (phase 2).
- **Helmet**: tiny or distant riders and heavy occlusion cause misses. Hair or caps are sometimes taken as a helmet. Riders squeezed onto one scooter can overlap enough (IoU > 0.5) that dedupe logs fewer rows than boxes drawn.
- All checkpoints are segmentation models. YOLOE has no inference switch to skip the mask branch, so masks are computed and ignored (we only read boxes).
- The first run needs internet (model, text encoder, CLIP tokenizer).

## Phase 2 (not implemented, needs tracking)
- Signal jumping (needs signal state + vehicle tracks across a stop line).
- Wrong-side driving (needs per-vehicle direction from tracks).
- Parked-vs-moving for encroachment, and one log per object instead of per cooldown window.

## Layout
```
config.yaml        settings, prompts, thresholds, profiles
run.py             CLI
app.py             Streamlit demo
core/detector.py   loads YOLOE once, sets prompts once, single pass per frame
core/pipeline.py   reads source, frame skip, routes to modules, writes outputs
core/logger.py     CSV, snapshots, dedupe
core/utils.py      IoU, point-in-polygon, drawing
modules/           pothole.py, garbage.py, helmet.py, encroachment.py
```

`samples/` and `outputs/` are not in the repo. Put your own test images/videos in `samples/`. The development tests used Wikimedia Commons road photos and the Intel IoT DevKit `person-bicycle-car-detection.mp4` sample video.

## Phone-use check (separate sub-unit)

`phone_monitor/phone_use.py` checks a rider's phone screen. Google Maps on screen means navigation, which is allowed. Anything else (YouTube, Shorts, etc.) is flagged as a distracted rider, whether the rider is stopped or moving. It runs on its own and is not part of `run.py`.

```bash
python phone_monitor/phone_use.py --source video.mp4 --out outputs/phone
```

It writes `annotated.mp4` (green "OK - NAVIGATION IN USE" or red "VIOLATION - DISTRACTED RIDER") and `screen_scores.csv` with the per-check scores. The decision mixes a map-colour cue (share of map-blue/green pixels on the lit screen) with a CLIP zero-shot score, averaged over the last 7 checks.
