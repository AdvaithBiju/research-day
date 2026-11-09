"""CLI: python run.py --source <image|video|0|rtsp/http url> --profile dashcam --out outputs/"""
import argparse
import os
import sys

# Run from the project folder so the model + text encoder are downloaded/cached here once.
os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.getcwd())

from core.pipeline import Pipeline, load_config  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Road monitoring detection (YOLOE zero-shot)")
    ap.add_argument("--source", required=True, help="image/video path, 0 for webcam, or rtsp/http URL")
    ap.add_argument("--profile", choices=["dashcam", "cctv", "phone", "wrongside", "all"], help="overrides module toggles")
    ap.add_argument("--out", default="outputs", help="output folder")
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--show", action="store_true", help="show a live preview window")
    args = ap.parse_args()

    cfg = load_config(args.config, args.profile)
    Pipeline(cfg).run(args.source, args.out, show=args.show)


if __name__ == "__main__":
    main()
