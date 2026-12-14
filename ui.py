"""Look of the app: pixel-art Bangalore road theme (NAMMA header with a riding auto,
retro windows with an X title bar). Only HTML/CSS here; app.py holds the logic."""
import base64
import os

PAL = {
    "K": "#141414", "Y": "#f7c41a", "G": "#1f8a3c", "g": "#156b2d", "W": "#9fd8ef",
    "D": "#2b2b33", "B": "#8a4b2a", "T": "#232323", "H": "#9a9a9a", "L": "#fff6a8",
    "R": "#e0312b", "S": "#7d7d7d", "s": "#bdbdbd", "w": "#f2f2f2", "N": "#5b5b66",
    "P": "#7a4fb5", "p": "#a77be0", "C": "#c98b5c", "c": "#a86d43",
    "h": "#1c1410", "E": "#3a2a20", "e": "#ffffff", "M": "#5a2e2e", "u": "#2d5fa8",
}

AUTO = [
    "........KKKKKKKKKKKKKKKKKKKKKKKK......",
    ".......KKKKKKKKKKKKKKKKKKKKKKKKKK.....",
    "......KYYYYYYYYYYYYYYYYYYYYYYYYYYK....",
    ".....KYWWWWWWWKDDDDDDDDDDDDDDDDDYK....",
    "....KYWWWWWWWWKDDDDDDDDDDDDDDDDDYK....",
    "....KYWWWWWWWWKDDDDDDDDDDDDDDDDDYK....",
    "...KYYWWWWWWWWKDDDDDDDDDBBBBBBBDYK....",
    "...KYYYYYYYYYYKDDDDDDDDDBBBBBBBDYK....",
    "..KYYYYYYYYYYYKDDDDDDDDDBBBBBBBDYK....",
    "..KGGGGGGGGGGGKGGGGGGGGGGGGGGGGGGGK...",
    "..KGGGGGGGGGGGKGGGGGGGGGGGGGGGGGGGK...",
    ".KLGGGGGGGGGGGKGGGGGGGGGGGGGGGGGGGRK..",
    ".KLGGGGGGGGGGGKGGGGGGGGGGGGGGGGGGGRK..",
    ".KggggggggggggKggggggggggggggggggggK..",
    ".KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKSS",
    "...KKKK................KKKK...........",
    "..KTTTTK..............KTTTTK..........",
    ".KTTHHTTK............KTTHHTTK.........",
    ".KTTHHTTK............KTTHHTTK.........",
    "..KTTTTK..............KTTTTK..........",
    "...KKKK................KKKK...........",
]

PUFF = [
    "..ssss..",
    ".swwwws.",
    "swwwwwws",
    "swwwwwws",
    ".swwwws.",
    "..ssss..",
]

SKYLINE = [
    "..............................PP...........................................................",
    ".............................PppP..........................................................",
    "............................PppppP.........................................................",
    ".........NNNN..............PPPPPPPP...............NNNNNN..............GG...................",
    ".........NwNN...NNNNNN.....PpPpPpPP.....NNNN......NwNwNN.............GGGG.......NNNNN......",
    "....NNNN.NNwN...NwNwNN.....PPPPPPPP.....NwNN......NNNNNN............GGGGGG......NwNwN......",
    "....NwNN.NwNN...NNNNNN...PPPPPPPPPPPP...NNwN..GG..NwNwNN..NNNNN.....GGGGGG......NNNNN..GG..",
    "....NNwN.NNNN...NwNwNN...PpPpPpPpPpPP...NwNN.GGGG.NNNNNN..NwNwN......GGGG.......NwNwN.GGGG.",
    "....NNNN.NwNN...NNNNNN...PPPPPPPPPPPP...NNNN.GGGG.NwNwNN..NNNNN.......cc........NNNNN.GGGG.",
    "....NwNN.NNNN...NwNwNN...PpPpPpPpPpPP...NwNN..cc..NNNNNN..NwNwN.......cc........NwNwN..cc..",
]

ROAD = [
    "S" * 91,
    "N" * 91,
    "N" * 91,
    "NNN" + "YYYYYNNNNNN" * 8,
    "N" * 91,
    "N" * 21 + "KKKK" + "N" * 48 + "KKK" + "N" * 15,
    "N" * 20 + "KKDDKK" + "N" * 46 + "KDDK" + "N" * 15,
    "N" * 21 + "KKKK" + "N" * 48 + "KKK" + "N" * 15,
]

# Placeholder faces. Put real photos at static/faces/advaith.jpg and static/faces/angel.jpg
# and they are pixelated automatically instead.
FACE_A = [
    "....hhhhhhhh....", "...hhhhhhhhhh...", "..hhhhhhhhhhhh..", "..hhCCCCCCCChh..",
    "..hCCCCCCCCCCh..", "..CCeECCCCeECC..", "..CCCCCCCCCCCC..", "..CCCCCccCCCCC..",
    "...CCCCCCCCCC...", "...CCCMMMMCCC...", "....CCCCCCCC....", ".....CCCCCC.....",
    "...uuuCCCCuuu...", ".uuuuuuuuuuuuuu.", "uuuuuuuuuuuuuuuu", "uuuuuuuuuuuuuuuu",
]
FACE_B = [
    "...hhhhhhhhhh...", "..hhhhhhhhhhhh..", ".hhhhhhhhhhhhhh.", ".hhhCCCCCCCChhh.",
    ".hhCCCCCCCCCChh.", ".hhCeECCCCeECCh.", ".hhCCCCCCCCCChh.", ".hhCCCCccCCCChh.",
    ".hhhCCCCCCCChhh.", ".hhhCCRRRRCChhh.", ".hhhhCCCCCChhhh.", ".hhhhhCCCChhhhh.",
    "..hPPPCCCCPPPh..", ".PPPPPPPPPPPPPP.", "PPPPPPPPPPPPPPPP", "PPPPPPPPPPPPPPPP",
]


def pixels(rows, px, cls=""):
    w = max(len(r) for r in rows)
    out = [f'<svg class="{cls}" xmlns="http://www.w3.org/2000/svg" width="{w*px}" height="{len(rows)*px}" '
           f'viewBox="0 0 {w} {len(rows)}" shape-rendering="crispEdges">']
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in PAL:
                out.append(f'<rect x="{x}" y="{y}" width="1.02" height="1.02" fill="{PAL[ch]}"/>')
    out.append("</svg>")
    svg = "".join(out).replace(f'class="{cls}" ', "")
    b64 = base64.b64encode(svg.encode()).decode()
    return (f'<img class="{cls}" src="data:image/svg+xml;base64,{b64}" width="{w*px}" height="{len(rows)*px}" '
            'style="image-rendering: pixelated" alt="">')


def pixel_photo(path, size=24, px=6):
    """A real photo shrunk to size x size blocks and shown with hard pixel edges."""
    from PIL import Image
    with Image.open(path) as im:
        im = im.convert("RGB")
        s = min(im.size)
        im = im.crop(((im.width - s) // 2, (im.height - s) // 2, (im.width + s) // 2, (im.height + s) // 2))
        im = im.resize((size, size), Image.BILINEAR).quantize(24).convert("RGB")
        im = im.resize((size * px, size * px), Image.NEAREST)
        import io
        buf = io.BytesIO()
        im.save(buf, "PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f'<img class="nm-face" src="data:image/png;base64,{b64}" width="{size*px}" height="{size*px}">'


def face(name, fallback):
    for ext in ("jpg", "jpeg", "png"):
        p = os.path.join("static", "faces", f"{name}.{ext}")
        if os.path.exists(p):
            return pixel_photo(p, 24, 128 // 24 + 1)
    return pixels(fallback, 8, "nm-face")


YEL, GRN, RED, PUR, PANEL, BG = "#f7c41a", "#1f8a3c", "#e0312b", "#2a1f4a", "#1a1a24", "#0d0d12"
AUTO_PX = 15
AUTO_W, AUTO_H = len(AUTO[0]) * AUTO_PX, len(AUTO) * AUTO_PX

CSS = f"""
<style>
@font-face {{ font-family: 'Press Start 2P'; src: url('/app/static/PressStart2P-Regular.ttf') format('truetype'); }}
@font-face {{ font-family: 'VT323'; src: url('/app/static/VT323-Regular.ttf') format('truetype'); }}

.stApp {{ background: {BG}; }}
header[data-testid="stHeader"] {{ background: transparent; }}
.block-container, [data-testid="stMainBlockContainer"] {{ max-width: 100% !important; padding: 2.2rem 2.5rem 1rem; }}
.stApp p, .stApp label, .stApp li, [data-testid="stMarkdownContainer"], [data-testid="stCaptionContainer"],
[data-testid="stFileUploaderDropzoneInstructions"] div, .stApp input {{
    font-family: 'VT323', monospace !important; font-size: 24px; }}
.stApp h1, .stApp h2, .stApp h3 {{ font-family: 'Press Start 2P', monospace !important; color: {YEL}; }}
.stApp h3 {{ font-size: 15px !important; }}
.stButton button p, .stDownloadButton button p, [data-testid="stFormSubmitButton"] button p {{
    font-family: 'Press Start 2P', monospace !important; font-size: 11px !important; }}

/* retro windows: every st.container(key="win_...") */
[class*="st-key-win_"] {{ border: 4px solid {YEL}; background: {PANEL}; box-shadow: 8px 8px 0 #000;
    padding: 0 24px 22px; margin-bottom: 26px; gap: 14px; }}
[class*="st-key-win_"].st-key-win_results {{
    box-shadow: 8px 8px 0 -4px {BG}, 8px 8px 0 0 {YEL}, 16px 16px 0 -4px {BG}, 16px 16px 0 0 {YEL}; }}
.nm-bar {{ display: flex; align-items: center; gap: 14px; background: {YEL}; color: #000; margin: 0 -24px;
    padding: 7px 12px; border-bottom: 4px solid #000; font-family: 'Press Start 2P', monospace; font-size: 13px; }}
.nm-bar .code {{ margin-left: auto; font-size: 10px; }}

/* header */
.st-key-win_hero {{ padding: 0; gap: 0; }}
.st-key-win_hero .nm-bar {{ margin: 0; }}
.nm-hero {{ background: {PUR}; overflow: hidden; position: relative; }}
.nm-sky {{ padding-top: 22px; text-align: center; }}
.nm-sky img {{ display: block; width: 100%; height: auto; max-height: 120px; object-fit: contain; }}
.nm-stage {{ position: relative; height: {AUTO_H + 6}px; margin-top: 10px; }}
.nm-ride {{ position: absolute; left: 50%; top: 0; width: {AUTO_W}px; height: {AUTO_H}px; margin-left: -{AUTO_W // 2 - 20}px;
    animation: nm-ride 7s 0.8s 1 both; }}
.nm-auto {{ animation: nm-bob 0.24s steps(2) infinite; }}
.nm-auto img {{ display: block; }}
@keyframes nm-ride {{
  0%     {{ transform: translateX(0); animation-timing-function: cubic-bezier(.5, 0, 1, .6); }}
  42%    {{ transform: translateX(-2600px); }}
  42.1%  {{ transform: translateX(2600px); animation-timing-function: cubic-bezier(0, .5, .35, 1); }}
  88%    {{ transform: translateX(0); }}
  100%   {{ transform: translateX(0); }}
}}
@keyframes nm-bob {{ 0% {{ transform: translateY(0); }} 100% {{ transform: translateY(-3px); }} }}
.nm-puff {{ position: absolute; left: {36 * AUTO_PX}px; top: {13 * AUTO_PX}px; opacity: 0;
    animation: nm-puff 1.6s linear infinite; }}
.nm-puff.p2 {{ animation-delay: .55s; }}
.nm-puff.p3 {{ animation-delay: 1.1s; }}
@keyframes nm-puff {{
  0%   {{ transform: translate(0, 0) scale(.6); opacity: .95; }}
  100% {{ transform: translate(70px, -90px) scale(1.6); opacity: 0; }}
}}
.nm-namma {{ position: absolute; left: 0; right: 0; top: {8 * AUTO_PX}px; text-align: center; z-index: 3;
    font-family: 'Press Start 2P', monospace; font-size: 84px; letter-spacing: 6px; color: {YEL};
    text-shadow: 6px 0 #000, -6px 0 #000, 0 6px #000, 0 -6px #000, 6px 6px #000, -6px -6px #000,
                 6px -6px #000, -6px 6px #000, 12px 12px 0 #000; }}
.nm-road img {{ display: block; width: 100%; height: auto; }}
.nm-title {{ background: {PANEL}; text-align: center; font-family: 'Press Start 2P', monospace; font-size: 26px;
    color: #fff; text-shadow: 3px 3px 0 #000; padding: 22px 0 6px; }}
.nm-sub {{ background: {PANEL}; text-align: center; font-family: 'VT323', monospace; font-size: 26px; color: #b9b9c6;
    padding-bottom: 22px; }}
@media (prefers-reduced-motion: reduce) {{ .nm-ride, .nm-auto, .nm-puff {{ animation: none; }} }}

/* brief */
.nm-brief {{ font-family: 'VT323', monospace; font-size: 27px; line-height: 1.25; color: #dcdce6; }}
.nm-chips {{ display: flex; gap: 12px; flex-wrap: wrap; margin-top: 14px; }}
.nm-chip {{ font-family: 'Press Start 2P', monospace; font-size: 11px; padding: 8px 12px; border: 3px solid #000;
    box-shadow: 3px 3px 0 #000; color: #000; }}

/* upload */
[data-testid="stForm"] {{ border: 0; padding: 0; }}
[data-testid="stFileUploaderDropzone"] {{ border: 4px dashed {YEL}; border-radius: 0; background: #23232f; padding: 22px; }}
[data-testid="stFileUploaderDropzoneInstructions"] span, [data-testid="stFileUploaderDropzoneInstructions"] small {{
    font-family: 'VT323', monospace !important; font-size: 20px !important; }}
[data-testid="stFileUploaderDropzone"] button {{ border-radius: 0; border: 3px solid #000; box-shadow: 3px 3px 0 #000; }}

/* buttons */
.stButton button, .stDownloadButton button, [data-testid="stFormSubmitButton"] button {{
    border-radius: 0; border: 3px solid #000; box-shadow: 4px 4px 0 #000; min-height: 40px; height: 40px;
    display: flex; align-items: center; justify-content: center; }}
.stButton button p, .stDownloadButton button p, [data-testid="stFormSubmitButton"] button p {{
    margin: 0 !important; line-height: 1 !important; }}
.stApp button [data-testid="stMarkdownContainer"], .stApp button [data-testid="stMarkdownContainer"] p {{
    font-family: 'Press Start 2P', monospace !important; font-size: 11px !important; line-height: 1 !important; }}
[data-testid="stFormSubmitButton"] button {{ background: {GRN}; color: #fff; }}
.st-key-xl_all button, .st-key-xl_one button {{ background: {YEL}; color: #000; }}
[class*="st-key-view_"] button {{ background: #2d5fa8; color: #fff; padding: 0 8px; }}
[class*="st-key-del_"] button {{ background: {RED}; color: #fff; padding: 0 12px; }}
.st-key-del_yes button {{ background: {RED}; color: #fff; }}

/* results table */
.nm-th {{ font-family: 'Press Start 2P', monospace; font-size: 11px; color: {YEL}; }}
.nm-cell {{ font-family: 'VT323', monospace; font-size: 23px; line-height: 1.1; }}
.nm-st {{ display: inline-block; font-family: 'Press Start 2P', monospace; font-size: 10px; padding: 5px 7px;
    border: 2px solid #000; color: #000; }}
.nm-st.done {{ background: #5fd68a; }} .nm-st.queued {{ background: #bdbdbd; }}
.nm-st.processing {{ background: {YEL}; }} .nm-st.failed {{ background: {RED}; color: #fff; }}
.nm-rule {{ border-top: 3px solid #26263a; margin: 2px 0; }}
.nm-confirm {{ font-family: 'Press Start 2P', monospace; font-size: 12px; color: #fff; background: {RED};
    border: 3px solid #000; padding: 10px 12px; }}

/* team */
.nm-team {{ display: grid; grid-template-columns: 1fr 1fr; gap: 30px; padding: 4px 16px 10px 0; }}
.nm-card {{ border: 4px solid {YEL}; background: {PANEL};
    box-shadow: 8px 8px 0 -4px {PANEL}, 8px 8px 0 0 {YEL}, 16px 16px 0 -4px {PANEL}, 16px 16px 0 0 {YEL}; }}
.nm-card .nm-bar {{ margin: 0; font-size: 12px; }}
.nm-card .in {{ display: flex; gap: 18px; align-items: center; padding: 18px; }}
.nm-face {{ border: 4px solid {YEL}; background: #3b3b52; flex: none; image-rendering: pixelated; }}
.nm-name {{ font-family: 'Press Start 2P', monospace; font-size: 14px; color: #fff; line-height: 1.5; }}
.nm-meta {{ font-family: 'VT323', monospace; font-size: 26px; color: #b9b9c6; line-height: 1.15; margin-top: 6px; }}
.nm-foot {{ text-align: center; font-family: 'VT323', monospace; font-size: 22px; color: #7d7d8c; margin: 4px 0 30px; }}
</style>
"""


def bar(title, code=""):
    c = f'<span class="code">{code}</span>' if code else ""
    return f'<div class="nm-bar"><span>X</span><span>{title}</span>{c}</div>'


def hero():
    puff = pixels(PUFF, 7)
    return (
        bar("NAMMA.EXE", "0010111")
        + '<div class="nm-hero">'
        + f'<div class="nm-sky">{pixels(SKYLINE, 8)}</div>'
        + '<div class="nm-stage"><div class="nm-ride">'
        + f'<div class="nm-auto">{pixels(AUTO, AUTO_PX)}</div>'
        + "".join(f'<div class="nm-puff p{i}">{puff}</div>' for i in (1, 2, 3))
        + '</div><div class="nm-namma">NAMMA</div></div>'
        + f'<div class="nm-road">{pixels(ROAD, 12)}</div>'
        + '</div><div class="nm-title">ROAD MONITOR</div>'
        + '<div class="nm-sub">Bangalore road monitoring and detection</div>'
    )


def brief():
    chips = [("POTHOLE", "#ff5a4f"), ("GARBAGE", "#ffa53a"), ("NO HELMET", "#e06be0"),
             ("WRONG SIDE", "#f7e04a"), ("PHONE USE", "#6fb6ff")]
    return (
        bar("WHAT IS THIS?")
        + '<div class="nm-brief" style="margin-top:16px">Upload a road video or photo. The system scans it for potholes, '
        "garbage dumps, riders without a helmet, wrong-side riding and phone use on the bike (Google Maps is "
        "allowed, YouTube and other apps are flagged). Every issue comes with a picture and the time it was seen.</div>"
        + '<div class="nm-chips">'
        + "".join(f'<span class="nm-chip" style="background:{c}">{t}</span>' for t, c in chips)
        + "</div>"
    )


def team():
    def card(tab, name, cls, photo):
        return (f'<div class="nm-card">{bar(tab)}<div class="in">{photo}<div>'
                f'<div class="nm-name">{name}</div><div class="nm-meta">Christ University<br>{cls}</div>'
                "</div></div></div>")
    return (bar("THIS PROJECT WAS MADE BY") + '<div class="nm-team" style="margin-top:18px">'
            + card("ADVAITH", "ADVAITH BIJU", "4 BCA B", face("advaith", FACE_A))
            + card("ANGEL", "ANGEL MARY SONI", "4 BCA A", face("angel", FACE_B))
            + "</div>")


FOOT = '<div class="nm-foot">Namma Road Monitor - Research Day 2026</div>'
