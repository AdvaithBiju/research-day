"""Minimal demo UI: streamlit run app.py"""
import os
import sys
import tempfile

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.getcwd())

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from core.pipeline import Pipeline, load_config  # noqa: E402


@st.cache_resource
def get_pipeline(profile):
    # Model + prompt embeddings are built once per profile and reused across runs.
    return Pipeline(load_config("config.yaml", profile))


st.title("Road Monitoring Detection")
profile = st.selectbox("Profile", ["dashcam", "cctv", "phone"])
up = st.file_uploader("Upload image or video", type=["jpg", "jpeg", "png", "bmp", "webp", "mp4", "avi", "mov", "mkv"])

if up and st.button("Run"):
    tmp_dir = tempfile.mkdtemp(prefix="rm_")
    src = os.path.join(tmp_dir, up.name)
    with open(src, "wb") as f:
        f.write(up.getbuffer())
    out_dir = os.path.join("outputs", "streamlit_" + os.path.basename(tmp_dir))

    pipe = get_pipeline(profile)
    for mod, _ in pipe.modules.values():  # fresh per-run state (garbage persistence)
        if hasattr(mod, "tracks"):
            mod.tracks = []
    with st.spinner("Running..."):
        res = pipe.run(src, out_dir)

    s = res["stats"]
    st.write(f"Frames processed: {s['frames_processed']} / {s['frames_read']} | "
             f"avg inference {s['avg_inference_ms']:.1f} ms | pipeline FPS {s['pipeline_fps']:.1f}")

    if res["output"].endswith(".mp4"):
        with open(res["output"], "rb") as f:
            data = f.read()
        st.video(data)
        st.download_button("Download annotated video", data, "annotated.mp4")
    else:
        st.image(res["output"], channels="BGR")

    df = pd.DataFrame(res["rows"])
    st.subheader(f"Detections ({len(df)})")
    st.dataframe(df)
    with open(res["csv"], "rb") as f:
        st.download_button("Download CSV", f.read(), "detections.csv", "text/csv")
