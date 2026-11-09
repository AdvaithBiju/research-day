"""Combines finished runs into one page, grouped by offence.
Usage: python build_site.py outputs/run1 outputs/run2 ...   (writes outputs/index.html)"""
import csv
import html
import os
import sys
from urllib.parse import quote

import cv2

from core.logger import format_video_time

SECTIONS = [("helmet", "No helmet"), ("pothole", "Potholes"),
            ("garbage", "Garbage"), ("wrong_side", "Wrong side")]

PAGE = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Road Detections</title>
<style>
:root {{ --bg:#f6f7f9; --card:#fff; --text:#1c2128; --muted:#5d6775; --line:#dde1e7; --accent:#b3261e; }}
@media (prefers-color-scheme: dark) {{
  :root {{ --bg:#14171c; --card:#1e232a; --text:#e8ebef; --muted:#a2acb9; --line:#343b45; --accent:#ff8a80; }}
}}
* {{ box-sizing:border-box; }}
html {{ scroll-behavior:smooth; }}
body {{ margin:0; background:var(--bg); color:var(--text); font-family:system-ui,"Segoe UI",sans-serif; line-height:1.4; }}
header {{ padding:24px 16px 12px; max-width:1280px; margin:auto; }}
h1 {{ margin:0 0 4px; font-size:26px; }}
.note {{ margin:0; color:var(--muted); }}
nav {{ position:sticky; top:0; z-index:1; background:var(--bg); border-bottom:1px solid var(--line); }}
nav div {{ max-width:1280px; margin:auto; padding:10px 16px; display:flex; flex-wrap:wrap; gap:8px; }}
nav a {{ color:var(--text); text-decoration:none; padding:6px 12px; border:1px solid var(--line); border-radius:6px; background:var(--card); }}
nav b {{ color:var(--accent); margin-left:4px; }}
section {{ max-width:1280px; margin:auto; padding:24px 16px 8px; scroll-margin-top:56px; }}
h2 {{ margin:0 0 14px; font-size:21px; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(250px,1fr)); gap:14px; }}
.card {{ background:var(--card); border:1px solid var(--line); border-radius:8px; overflow:hidden; }}
.card img {{ display:block; width:100%; height:300px; object-fit:contain; background:#0d0f12; }}
dl {{ margin:0; padding:10px 12px; display:grid; grid-template-columns:max-content 1fr; gap:3px 10px; font-size:14px; }}
dt {{ color:var(--muted); }}
dd {{ margin:0; overflow-wrap:anywhere; }}
.empty {{ color:var(--muted); }}
</style>
<header>
  <h1>Road Detections</h1>
  <p class="note">{total} automated detections from {videos} videos. These have not been checked by a person. Click an image to enlarge it.</p>
</header>
<nav><div>{nav}</div></nav>
{sections}
</html>
"""


def load_run(run_dir):
    fps_by_source = {}
    with open(os.path.join(run_dir, "detections.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            src = row["source"]
            if src not in fps_by_source:
                cap = cv2.VideoCapture(src)
                fps_by_source[src] = cap.get(cv2.CAP_PROP_FPS) or 0
                cap.release()
            fps, frame = fps_by_source[src], int(row["frame_number"])
            name = os.path.basename(row["snapshot_path"].replace("\\", "/"))
            yield {
                "module": row["module"],
                "video": os.path.basename(src.replace("\\", "/")),
                "frame": frame,
                "time": format_video_time(frame / fps) if fps else row["timestamp"],
                "gps": row["gps"] or "not there",
                "image": "/".join(quote(p) for p in (os.path.basename(os.path.normpath(run_dir)), "snapshots", name)),
            }


def card(d):
    return (f'<article class="card"><a href="{d["image"]}" target="_blank" rel="noopener">'
            f'<img loading="lazy" src="{d["image"]}" alt="Detection at {html.escape(d["time"])}"></a>'
            f'<dl><dt>Timestamp</dt><dd>{html.escape(d["time"])}</dd>'
            f'<dt>Video</dt><dd>{html.escape(d["video"])}</dd>'
            f'<dt>GPS</dt><dd>{html.escape(d["gps"])}</dd></dl></article>')


def main(run_dirs):
    items = [d for run in run_dirs for d in load_run(run)]
    items.sort(key=lambda d: (d["video"], d["frame"]))
    nav, sections = [], []
    for key, title in SECTIONS:
        group = [d for d in items if d["module"] == key]
        nav.append(f'<a href="#{key}">{title}<b>{len(group)}</b></a>')
        body = (f'<div class="grid">{"".join(card(d) for d in group)}</div>' if group
                else '<p class="empty">Nothing detected.</p>')
        sections.append(f'<section id="{key}"><h2>{title} ({len(group)})</h2>{body}</section>')
    path = os.path.join("outputs", "index.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(PAGE.format(total=len(items), videos=len(run_dirs), nav="".join(nav), sections="".join(sections)))
    print(f"[site] {path}: {len(items)} detections, " +
          ", ".join(f'{key} {sum(d["module"] == key for d in items)}' for key, _ in SECTIONS))


if __name__ == "__main__":
    main(sys.argv[1:])
