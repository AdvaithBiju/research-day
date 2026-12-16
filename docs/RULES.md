# Detection rules: YOLOE + our rules

The system has two layers:

1. **YOLOE-26s (zero-shot, text prompts).** Finds things like `person`, `motorcycle`, `helmet`, `pothole` and gives each box a confidence score. It is never trained on our data, so it makes predictable mistakes.
2. **Our rules (`modules/*.py`, `core/utils.py`, `core/logger.py`).** Decide which of those boxes count as an offence. Every rule exists because of a specific mistake seen on real footage.

When a wrong detection is reported, it goes in the **Mistakes log** at the bottom with what caused it and which rule fixed it. Rules are listed per module so you can see why each one is there.

---

## Rules by module

### Pothole (`modules/pothole.py`)
| Rule | Why | Setting |
|---|---|---|
| Potholes come from a YOLO11 model trained on potholes, not from YOLOE | YOLOE's "pothole" prompt found 0–1 potholes on frames full of them. Six public models were compared on the same frames; this one found the most with no hits on clean roads | `pothole.model: models/pothole_yolo11.pt` (Hugging Face `SPatel02/pothole-detection-yolo11`) |
| Ignore pothole boxes below 30% confidence | Weak hits on the car bonnet / dashboard | `pothole.conf: 0.30` |
| Report a pothole only after 3 processed frames in a row | Mirrors, road markings and sky gave one-off hits (smooth-road clip: 13 false → 2) | `pothole.persist_frames: 3` |
| Ignore boxes touching the bottom 5% of the frame | Our own mirror, bonnet and handlebars were boxed | `pothole.ignore_bottom: 0.95` |
| Drop pothole boxes lying on a car, rickshaw, bus, truck, bike, person, manhole cover, drain grate, paving tiles or rock (YOLOE, same pass) | Rickshaw roofs (helmet_06_mumbai), a manhole and paving slabs (helmet_01_bangkok) were reported as potholes | `pothole.veto_prompts` |

### Helmet (`modules/helmet.py`, `core/utils.py: find_riders`)
| Rule | Why | Setting |
|---|---|---|
| A rider is a `person` whose centre is over a `motorcycle`, head above the bike and feet at it | People walking past or standing beside bikes were flagged | — |
| Skip the camera rider's own bike (wide box touching the bottom of the frame) | Dashcam handlebars were read as a motorcycle | — |
| Skip people cut off by the frame edge | Half-visible people have no visible head to check | — |
| Bicycles, cycle rickshaws and tricycles are exempt (distractor prompts) | Cyclists were flagged for no helmet | `helmet.min_conf: 0.1` |
| Each rider's upper body goes to a model trained on motorcyclists ("With Helmet" / "Without Helmet") | YOLOE could not tell small helmets from hair or caps | `helmet.helmet_model: models/helmet_yolov8n.pt` (Hugging Face `Ganesh-Nadkarni/helmet-detection-yolov8`) |
| Flag only when that model positively sees a bare head (≥45%). Seeing a helmet, or nothing, is not a violation | The old rule flagged every rider whose helmet it could not find: almost all far-away riders in the CCTV clips were false flags | `helmet.no_helmet_conf: 0.45` |
| Skip riders shorter than 90 px | Too small to judge either way | `helmet.min_rider_px: 90` |
| Before flagging, ask YOLOE about the head alone; `helmet` ≥ 45% overrules | The helmet model called black / dark-visor helmets bare heads. On 34 flags checked by eye, YOLOE gave those 0.50–0.82, real bare heads ≤ 0.40 | `helmet.head_helmet_conf: 0.45` |
| The bike must have moved (0.3 of its height) before the rider is judged | People sitting on stools or standing next to parked bikes were flagged (encroachment_01_dhaka) | `helmet.min_move: 0.3` |
| A helmeted rider whose helmet close-ups look like a half helmet (CLIP ViT-B/16, averaged over up to 15 views, at least 5) is flagged "half helmet" (`modules/half_helmet.py`) | Half helmets leave the ears and jaw open. Tuned on one video (two half helmets, one open-visor full helmet), so it is a demo, not a measured result | `helmet.half_score: 0.9`, `half_keep: 0.5`, `half_votes: 5` |
| Riders already known are followed when the frame edge cuts them off | Riders passing close to the camera lost their box | - |
| A single "no helmet" call is ignored once a helmet was clearly seen on that rider 3 times | A full helmet with the visor up was called bare-headed on one frame | - |

### Garbage (`modules/garbage.py`)
| Rule | Why | Setting |
|---|---|---|
| Separate high-resolution pass | Dumps are too small at 640 px | `garbage.imgsz: 1280`, `hires_every: 5` |
| A dump needs at least 5 `pile of trash bags` boxes clustered together | A single stone or stray bag was reported as a dump | `garbage.min_boxes: 5` |
| Must appear on 2 high-resolution passes in a row | One-frame flickers | `garbage.persist_frames: 2` |
| Distractor prompts (`rock`, `stone block`, `car`, `person`, `tree`, `bush`) | Rocks and concrete blocks matched the trash prompt | — |

### Wrong side (`modules/wrong_side.py`)
| Rule | Why | Setting |
|---|---|---|
| Follow each vehicle (motorcycle with rider, car, bus, truck) and use its real movement | The old colour rule (red = tail-light, white = headlight) was fooled by red clothes, red bikes and daytime headlights | — |
| Measure camera motion from the background. Shake/pan is subtracted; forward travel switches to the moving-camera rule | Phones shake; dashcams move | — |
| Fixed camera: wrong side = going against at least 4 vehicles in the same lane, 85% of them, after moving 1.5 of its own heights | Two-way roads: the other direction is another lane, so it is not compared | `min_others: 4`, `majority: 0.85`, `min_travel: 1.5` |
| Moving camera: wrong side = coming at us at oncoming speed on the side that most (≥4, 85%) oncoming vehicles in the video do not use | A fixed "drive on the left" flagged a legal oncoming car in a right-hand-traffic country (3950461309) | `approach_rate: 0.5` |
| A vehicle needs 5 sightings and must actually move | Parked vehicles and one-frame boxes have no direction | `min_points: 5` |
| Only straight-moving vehicles are judged or compared | Vehicles turning through a junction cross other lanes legally (Bangkok junction: 6 false → 2) | `min_straight: 0.85` |
| "Same lane" is measured in box heights and only along the stretch the other vehicle drove | A side-on bus looked like a huge lane; a car on a flyover matched a road below | `lane_width: 1.5` |
| Known limit: junctions with cross traffic are still hard. Needs labelled footage to measure | — | — |

### Encroachment (`modules/encroachment.py`)
| Rule | Why | Setting |
|---|---|---|
| Off unless a no-go polygon is set; bottom-centre of the box must be inside it | Needs a fixed camera view | `encroachment.polygon` |

### Logging (`core/logger.py`, applies to every module)
| Rule | Why |
|---|---|
| Follow a moving object across frames and log it once | The same rider was logged on many frames |
| Compare clothing colour so the same person isn't logged twice within 60 s | Same person re-logged after briefly leaving the frame (`reid_threshold`, `reid_window_s`) |
| Skip blurry crops of people; a sharper frame can still log them | Unreadable snapshots (`blur_threshold`). Not used for potholes: road surfaces always scored as blurry, so every pothole was dropped |
| Reset all memory at the start of every video | Previous video's garbage dump was reported on the next video, on a rider's head |

---

## Mistakes log

Newest first. **Status:** fixed / open.

| Date | What was seen | Cause | Rule / fix | Status |
|---|---|---|---|---|
| 2026-12-11 | Legal oncoming car flagged wrong side (3950461309); rickshaws at a Mumbai junction flagged | Drive side was hard-coded to left; junction rule too loose | Legal side learned from oncoming traffic; stricter same-lane rule | fixed, re-checking |
| 2026-12-11 | People sitting or walking next to parked bikes flagged "no helmet" (encroachment_01_dhaka) | Seated-rider check only looked at one frame | Bike must move before the rider is judged | fixed, re-checking |
| 2026-12-11 | Black helmets flagged "no helmet" (helmet_01_bangkok) | Trained helmet model reads dark helmets as heads | YOLOE head second opinion | fixed, re-checking |
| 2026-12-11 | Manhole, paving tiles, rickshaw roofs and a night-time blob reported as potholes | Pothole model fires on round / dark shapes | Veto on YOLOE objects | fixed, re-checking |
| 2026-12-11 | No potholes logged on videos full of potholes | YOLOE barely sees potholes (0–1 per frame), and the blur filter dropped every pothole that was found | Trained YOLO11 pothole model; blur filter for people only | fixed |
| 2026-12-11 | Riders wearing helmets flagged "no helmet" on overhead CCTV (cctv_02_bangkok frames 213, 222) | Riders ~50 px wide: helmet missed, close-up said "human head"/"cap"; missing helmet counted as a violation | Trained helmet model on the rider crop; flag only on a clear bare head; skip riders under 90 px | fixed |
| 2026-12-11 | Wrong-side detection unreliable | Facing guessed from colours | Rewritten on tracked movement (same-lane comparison / oncoming on our side) | fixed, needs labelled footage to measure |
| 2026-11-16 | Rider wearing a black helmet flagged "no helmet" (`wrong side .mp4`, 00:07.10 and 00:09.15) | 4K video shrunk to 640 px makes the helmet ~7 px, scoring 0.06–0.30 (needs 0.25). Head close-up sometimes says "cap"/"hair" instead of helmet. One bad frame is enough to log the rider, even if other frames showed the helmet (0.82 on frame 417, missed on 426). | Trained helmet model, flag only on a clear bare head, skip small riders (2026-12-11) | fixed |
| 2026-11-16 | Bike mirrors reported as potholes (13–26% confidence) | Pothole threshold was 12% because zero-shot pothole scores are low | Pothole threshold raised to 40% (replaced by trained model 2026-12-11) | fixed |
| 2026-11-13 | Riders going with traffic flagged as wrong side | White/khaki shirts read as headlights | Headlight must be lamp-shaped (commit `64f5285`) | fixed |
| 2026-11-13 | Garbage dump reported on a rider's head at the start of a video | Previous video's result carried over in the app | Reset per-video state (commit `31917ce`) | fixed |
| 2026-11-09 | Cyclists and bystanders flagged for no helmet; single stones flagged as garbage | Any person near a bike counted; one trash box counted as a dump | Seated-rider rule, cycle exemption, head close-up; garbage clusters + high-res pass (commit `6af0316`) | fixed |
| 2026-11-09 | Same offender logged many times | No tracking between frames | Tracking + clothing-colour re-ID (commit `35115e8`) | fixed |
