"""Demo UI: streamlit run app.py

Upload one or many videos/images. A background worker processes them one at a time
(all checks on) and saves each result under outputs/app_runs/<id>/, so results survive
a page refresh or a server restart. Click a result to see the pictures of every issue.
"""
import io
import json
import os
import re
import shutil
import sys
import threading
import time
import traceback
from datetime import datetime
from html import escape

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.getcwd())

import cv2  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.drawing.image import Image as XLImage  # noqa: E402
from openpyxl.styles import Alignment, Font  # noqa: E402
from PIL import Image  # noqa: E402

from core.logger import format_video_time  # noqa: E402
from core.pipeline import Pipeline, load_config  # noqa: E402
import ui  # noqa: E402

PROFILE = "all"  # every check: pothole, garbage, helmet, wrong side, phone use
RUNS_DIR = os.path.join("outputs", "app_runs")
UPLOAD_TYPES = ["mp4", "avi", "mov", "mkv", "jpg", "jpeg", "png", "bmp", "webp"]
COLUMNS = 3
THUMB_H = 160  # picture height in the Excel file, pixels

STATUS_TEXT = {"queued": "WAITING", "processing": "WORKING", "done": "DONE", "failed": "FAILED"}


# ---------- stored runs ----------

def meta_path(run_id):
    return os.path.join(RUNS_DIR, run_id, "meta.json")


def load_meta(run_id):
    with open(meta_path(run_id), encoding="utf-8") as f:
        return json.load(f)


def save_meta(meta):
    path = meta_path(meta["id"])
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
    os.replace(tmp, path)  # atomic, so the page never reads a half-written file


def list_runs():
    """All runs, newest upload first."""
    if not os.path.isdir(RUNS_DIR):
        return []
    runs = []
    for run_id in os.listdir(RUNS_DIR):
        try:
            runs.append(load_meta(run_id))
        except (OSError, ValueError):
            continue
    return sorted(runs, key=lambda m: m["id"], reverse=True)


def add_upload(up):
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", os.path.splitext(up.name)[0])[:40]
    run_id = f"{datetime.now():%Y%m%d-%H%M%S-%f}_{stem}"
    os.makedirs(os.path.join(RUNS_DIR, run_id))
    src = os.path.join(RUNS_DIR, run_id, "source" + os.path.splitext(up.name)[1].lower())
    with open(src, "wb") as f:
        f.write(up.getbuffer())
    save_meta({"id": run_id, "name": up.name, "uploaded": datetime.now().isoformat(timespec="seconds"),
               "status": "queued", "source": src, "rows": []})


def delete_run(run_id):
    """Removes an upload with its annotated video and pictures."""
    shutil.rmtree(os.path.join(RUNS_DIR, run_id), ignore_errors=True)


def summary(meta):
    if meta["status"] != "done":
        return "–"
    rows = meta["rows"]
    if not rows:
        return "No issues"
    counts = pd.Series([r["label"] for r in rows]).value_counts()
    return f"{len(rows)} issue{'s' if len(rows) > 1 else ''}: " + ", ".join(f"{n} {label}" for label, n in counts.items())


# ---------- background worker ----------

def video_fps(path):
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 0
    cap.release()
    return fps if 0 < fps <= 120 else 25.0  # same fallback as the pipeline


def process(pipe, meta):
    meta["status"] = "processing"
    meta["started"] = datetime.now().isoformat(timespec="seconds")
    save_meta(meta)
    try:
        res = pipe.run(meta["source"], os.path.join(RUNS_DIR, meta["id"]))  # run() resets per-video state
        is_video = res["output"].endswith(".mp4")
        fps = video_fps(meta["source"]) if is_video else None
        for r in res["rows"]:
            r["video_time"] = format_video_time(r["frame_number"] / fps) if is_video else ""
        meta.update(status="done", output=res["output"], is_video=is_video, rows=res["rows"], stats=res["stats"])
        os.remove(meta["source"])  # the annotated copy is kept; the upload isn't needed any more
    except Exception:
        meta.update(status="failed", error=traceback.format_exc(limit=3))
    meta["finished"] = datetime.now().isoformat(timespec="seconds")
    save_meta(meta)


def worker_loop():
    pipe = Pipeline(load_config("config.yaml", PROFILE))  # model + prompts loaded once
    while True:
        queued = [m for m in list_runs() if m["status"] == "queued"]
        if queued:
            try:
                process(pipe, queued[-1])  # oldest upload first
            except OSError:
                pass  # the result was removed (X) while it was being saved
        else:
            time.sleep(1)


@st.cache_resource
def start_worker():
    """One worker per server. Runs left mid-way by a previous server go back in the queue."""
    for m in list_runs():
        if m["status"] == "processing":
            m["status"] = "queued"
            save_meta(m)
    t = threading.Thread(target=worker_loop, daemon=True, name="road-monitor-worker")
    t.start()
    return t


# ---------- Excel ----------

def excel_bytes(runs):
    wb = Workbook()
    ws = wb.active
    ws.title = "Detections"
    headers = ["Video", "Offence", "Time in video", "Confidence", "Picture"]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for col, width in zip("ABCDE", (34, 16, 14, 12, 40)):
        ws.column_dimensions[col].width = width
    r = 2
    for meta in runs:
        for d in meta["rows"]:
            ws.cell(r, 1, meta["name"])
            ws.cell(r, 2, d["label"])
            ws.cell(r, 3, d.get("video_time", ""))
            ws.cell(r, 4, f"{d['confidence']:.0%}")
            if os.path.exists(d["snapshot_path"]):
                with Image.open(d["snapshot_path"]) as im:
                    im = im.convert("RGB")
                    im.thumbnail((THUMB_H * 2, THUMB_H))
                    buf = io.BytesIO()
                    im.save(buf, "JPEG", quality=85)
                pic = XLImage(buf)
                ws.add_image(pic, f"E{r}")
                ws.row_dimensions[r].height = pic.height * 0.75 + 6  # pixels -> points
            for c in range(1, 5):
                ws.cell(r, c).alignment = Alignment(vertical="center", wrap_text=True)
            r += 1
    if r == 2:
        ws.cell(2, 1, "No issues found")
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


@st.cache_data(show_spinner="Building Excel file…")
def cached_excel(run_ids, key):
    # key holds each run's finish time, so a re-processed run builds a fresh file
    return excel_bytes([load_meta(i) for i in run_ids])


def excel_for(runs):
    done = [m for m in runs if m["status"] == "done"]
    key = "|".join(m["id"] + m.get("finished", "") for m in done)
    return cached_excel(tuple(m["id"] for m in done), key)


# ---------- pages ----------

def html(markup):
    st.html(markup)


def list_page():
    main, side = st.columns([2.5, 1], gap="medium")
    with main:
        with st.container(key="card_upload"):
            html(ui.head("Upload videos or images"))
            with st.form("upload", clear_on_submit=True):
                files = st.file_uploader("Select many at once, up to 4 GB each",
                                         type=UPLOAD_TYPES, accept_multiple_files=True)
                if st.form_submit_button("UPLOAD AND PROCESS") and files:
                    for up in files:
                        add_upload(up)
                    st.toast(f"Added {len(files)} file(s) to the queue")
        with st.container(key="card_results"):
            results_table()
    with side:
        with st.container(key="card_about"):
            html(ui.about())

    html(ui.team())
    html(ui.FOOT)


WIDTHS = [2.3, 1.5, 1.25, 3, 1.05, 0.55]


@st.fragment(run_every=3)
def results_table():
    """Refreshes itself every 3 s so statuses update while videos process."""
    runs = list_runs()
    head, dl = st.columns([3, 1.3], vertical_alignment="center")
    head.html(ui.head(f"Results ({len(runs)})"))
    if not runs:
        html('<div class="nm-empty">Your results will appear here.</div>')
        return
    if any(m["status"] == "done" for m in runs):
        dl.download_button("EXCEL, ALL VIDEOS", excel_for(runs), "road_monitor_all_videos.xlsx",
                           use_container_width=True, key="xl_all")

    for col, title in zip(st.columns(WIDTHS), ["VIDEO", "UPLOADED", "STATUS", "RESULT", "", ""]):
        col.html(f'<div class="nm-th">{title}</div>')
    confirm = st.session_state.get("confirm_delete")
    for m in runs:
        html('<div class="nm-rule"></div>')
        c = st.columns(WIDTHS, vertical_alignment="center")
        c[0].html(f'<div class="nm-cell">{escape(m["name"])}</div>')
        c[1].html(f'<div class="nm-cell m">{m["uploaded"][5:16].replace("T", " ")}</div>')
        c[2].html(f'<span class="nm-st {m["status"]}">{STATUS_TEXT.get(m["status"], m["status"])}</span>')
        c[3].html(f'<div class="nm-cell">{summary(m)}</div>')
        if m["status"] in ("done", "failed"):
            if c[4].button("VIEW", key="view_" + m["id"], use_container_width=True):
                st.query_params["video"] = m["id"]
                st.rerun()
        # A video being processed can't be removed until it finishes.
        if c[5].button("X", key="del_" + m["id"], disabled=m["status"] == "processing",
                       help="Remove this result"):
            st.session_state["confirm_delete"] = m["id"]
            st.rerun(scope="fragment")
        if confirm == m["id"]:
            q, yes, no = st.columns([4, 1.2, 1.2], vertical_alignment="center")
            q.html(f'<div class="nm-confirm">Remove this result? ({escape(m["name"])})</div>')
            if yes.button("YES, REMOVE", key="del_yes", use_container_width=True):
                delete_run(m["id"])
                st.session_state.pop("confirm_delete", None)
                st.rerun(scope="fragment")
            if no.button("NO", key="del_no", use_container_width=True):
                st.session_state.pop("confirm_delete", None)
                st.rerun(scope="fragment")


def detail_page(run_id):
    try:
        meta = load_meta(run_id)
    except (OSError, ValueError):
        meta = None
    with st.container(key="card_detail"):
        html(ui.head(escape(meta["name"]) if meta else "Result"))
        if st.button("BACK TO ALL RESULTS", key="back"):
            del st.query_params["video"]
            st.rerun()
        if meta is None:
            st.error("This result no longer exists.")
            return
        if meta["status"] == "failed":
            st.error("Processing failed.")
            st.code(meta.get("error", ""))
            return
        if meta["status"] != "done":
            st.info("Still processing. Go back and check again in a while.")
            return

        rows = meta["rows"]
        left, right = st.columns([3, 1.3], vertical_alignment="center")
        left.markdown(summary(meta))
        right.download_button("EXCEL, THIS VIDEO", excel_for([meta]),
                              os.path.splitext(meta["name"])[0] + "_results.xlsx", use_container_width=True,
                              key="xl_one")

        if not rows:
            st.success("No issues found.")
        for label in sorted({r["label"] for r in rows}):
            group = [r for r in rows if r["label"] == label]
            st.subheader(f"{label.capitalize()} ({len(group)})")
            cols = st.columns(COLUMNS)
            for i, r in enumerate(group):
                caption = f"{r['confidence']:.0%} confidence"
                if r.get("video_time"):
                    caption = f"at {r['video_time']} · {caption}"
                cols[i % COLUMNS].image(r["snapshot_path"], caption=caption, use_container_width=True)

    with st.container(key="card_video"):
        html(ui.head("Annotated result"))
        if meta["is_video"]:
            st.video(meta["output"])
            with open(meta["output"], "rb") as f:
                st.download_button("DOWNLOAD ANNOTATED VIDEO", f, "annotated_" + os.path.basename(meta["name"]))
        else:
            st.image(meta["output"])
        s = meta["stats"]
        st.caption(f"Frames processed: {s['frames_processed']} / {s['frames_read']} | "
                   f"avg inference {s['avg_inference_ms']:.1f} ms | took {meta['started'][11:]} → {meta['finished'][11:]}")
        with st.expander("Detections table"):
            st.dataframe(pd.DataFrame(rows))


st.set_page_config(page_title="Namma Road Monitor", layout="wide")
os.makedirs(RUNS_DIR, exist_ok=True)
start_worker()
html(ui.CSS)
html(ui.topbar())
html(ui.hero())

if "video" in st.query_params:
    detail_page(st.query_params["video"])
else:
    list_page()
