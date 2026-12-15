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
    "N" * 21 + "KKKK" + "N" * 46 + "KKKK" + "N" * 16,
    "N" * 20 + "KKDDKK" + "N" * 44 + "KKDDKK" + "N" * 15,
    "N" * 21 + "KKKK" + "N" * 46 + "KKKK" + "N" * 16,
    "N" * 91,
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


def pixels(rows, px, cls="", stretch=False):
    w = max(len(r) for r in rows)
    out = [f'<svg class="{cls}" xmlns="http://www.w3.org/2000/svg" width="{w*px}" height="{len(rows)*px}" '
           f'viewBox="0 0 {w} {len(rows)}" shape-rendering="crispEdges"'
           + (' preserveAspectRatio="none"' if stretch else "") + ">"]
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
            return pixel_photo(p, 24, 4)
    return pixels(fallback, 8, "nm-face")


# ---------- look: clean navy + gold, tartan grid background, pixel art only in the hero ----------
NAVY, CARD, LINE, GOLD, TEXT, MUTED, RED = "#0a1530", "#0f1d3d", "#24365e", "#e6b43c", "#f3f1ea", "#93a0bd", "#e5534b"
AUTO_PX = 12
AUTO_W, AUTO_H = len(AUTO[0]) * AUTO_PX, len(AUTO) * AUTO_PX
SANS = "'Space Grotesk', 'Segoe UI', sans-serif"

CSS = f"""
<style>
@font-face {{ font-family: 'Space Grotesk'; src: url('/app/static/SpaceGrotesk.ttf') format('truetype'); font-weight: 300 700; }}

.stApp {{
  background-color: {NAVY};
  background-image:
    repeating-linear-gradient(90deg, transparent 0 226px, rgba(230,180,60,.09) 226px 230px, transparent 230px 236px,
                              rgba(0,0,0,.22) 236px 262px, transparent 262px 268px, rgba(230,180,60,.09) 268px 272px),
    repeating-linear-gradient(0deg, transparent 0 226px, rgba(230,180,60,.09) 226px 230px, transparent 230px 236px,
                              rgba(0,0,0,.22) 236px 262px, transparent 262px 268px, rgba(230,180,60,.09) 268px 272px);
}}
header[data-testid="stHeader"] {{ background: transparent; }}
.block-container, [data-testid="stMainBlockContainer"] {{ max-width: 100% !important; padding: 1.2rem 2.2rem 1rem; }}
.stApp, .stApp p, .stApp label, .stApp li, .stApp input, .stApp button,
[data-testid="stMarkdownContainer"], [data-testid="stCaptionContainer"] {{ font-family: {SANS} !important; color: {TEXT}; }}
.stApp p {{ font-size: 16px; }}
.stApp h1, .stApp h2, .stApp h3 {{ font-family: {SANS} !important; color: {TEXT}; font-weight: 700; }}

/* top bar */
.nm-top {{ display: flex; align-items: center; gap: 16px; padding: 4px 4px 16px; border-bottom: 1px solid {LINE}; }}
.nm-logo {{ font-family: {SANS}; font-weight: 700; font-size: 32px; letter-spacing: .5px; color: {TEXT}; }}
.nm-logo b {{ color: {GOLD}; }}
.nm-org {{ border-left: 1px solid {LINE}; padding-left: 14px; line-height: 1.15; }}
.nm-org .a {{ font-family: {SANS}; font-weight: 700; font-size: 13px; letter-spacing: 1.5px; color: {TEXT}; }}
.nm-org .b {{ font-family: {SANS}; font-size: 13px; color: {MUTED}; }}
[data-testid="stStatusWidget"] {{ display: none; }}
.nm-tagline {{ margin-left: auto; margin-right: 34px; font-family: {SANS}; font-size: 15px; letter-spacing: 2px; color: {MUTED}; }}
.nm-tagline i {{ color: {GOLD}; font-style: normal; padding: 0 6px; }}

/* cards: every st.container(key="card_...") */
[class*="st-key-card_"] {{ background: rgba(15,29,61,.88); border: 1px solid {LINE}; border-radius: 16px;
    padding: 22px 24px; gap: 12px; }}
.st-key-card_upload {{ border: 1.5px solid {GOLD}; }}
.nm-h {{ display: flex; align-items: center; gap: 10px; font-family: {SANS}; font-weight: 700; font-size: 21px; color: {TEXT}; }}
.nm-h .n {{ margin-left: auto; font-size: 13px; font-weight: 400; color: {MUTED}; }}
.nm-pill {{ display: inline-block; font-family: {SANS}; font-size: 11px; font-weight: 600; letter-spacing: 1.6px;
    padding: 3px 10px; border: 1px solid {GOLD}; color: {GOLD}; border-radius: 999px; text-transform: uppercase; }}

/* hero */
.nm-hero {{ position: relative; overflow: hidden; border-radius: 16px; border: 1px solid {LINE};
    background: linear-gradient(180deg, rgba(10,21,48,.2), rgba(15,29,61,.85)); margin: 18px 0 22px; }}
.nm-sky {{ padding-top: 22px; }}
.nm-sky img {{ display: block; margin: 0 auto; width: 70%; max-width: 900px; height: auto; opacity: .9; }}
.nm-stage {{ position: relative; height: {AUTO_H + 4}px; margin-top: 18px; }}
.nm-ride {{ position: absolute; left: 50%; top: 0; width: {AUTO_W}px; height: {AUTO_H}px; margin-left: -{AUTO_W // 2 - 16}px;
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
@keyframes nm-bob {{ 0% {{ transform: translateY(0); }} 100% {{ transform: translateY(-2px); }} }}
.nm-puff {{ position: absolute; left: {36 * AUTO_PX}px; top: {13 * AUTO_PX}px; opacity: 0; animation: nm-puff 1.6s linear infinite; }}
.nm-puff.p2 {{ animation-delay: .55s; }}
.nm-puff.p3 {{ animation-delay: 1.1s; }}
@keyframes nm-puff {{ 0% {{ transform: translate(0,0) scale(.6); opacity: .9; }} 100% {{ transform: translate(60px,-80px) scale(1.5); opacity: 0; }} }}
.nm-namma {{ position: absolute; left: 0; right: 0; top: {7 * AUTO_PX}px; text-align: center; z-index: 3;
    font-family: {SANS}; font-weight: 700; font-size: 104px; line-height: 1; letter-spacing: 2px; color: {TEXT};
    text-shadow: 0 4px 0 {NAVY}, 0 0 24px rgba(10,21,48,.95), 0 0 6px rgba(10,21,48,.95); }}
.nm-road img {{ display: block; width: 100%; height: 80px; }}
.nm-title {{ text-align: center; font-family: {SANS}; font-weight: 700; font-size: 46px; line-height: 1.1; color: {TEXT};
    padding: 22px 0 4px; }}
.nm-title b {{ color: {GOLD}; }}
.nm-sub {{ text-align: center; font-family: {SANS}; font-size: 17px; color: {MUTED}; padding-bottom: 24px; }}
@media (prefers-reduced-motion: reduce) {{ .nm-ride, .nm-auto, .nm-puff {{ animation: none; }} }}

/* about */
.nm-brief {{ font-family: {SANS}; font-size: 16px; line-height: 1.6; color: #d3d8e6; }}
.stApp ul.nm-checks {{ list-style: none; padding: 0 !important; margin: 12px 0 0; }}
.stApp .nm-checks li {{ margin: 0; display: flex; align-items: center; gap: 12px; padding: 10px 0; border-top: 1px solid {LINE};
    font-family: {SANS}; font-size: 15px; color: {TEXT}; }}
.nm-checks .dot {{ width: 12px; height: 12px; border-radius: 3px; flex: none; }}
.nm-checks .d {{ margin-left: auto; color: {MUTED}; font-size: 13px; }}

/* upload */
[data-testid="stForm"] {{ border: 0; padding: 0; }}
[data-testid="stFileUploaderDropzone"] {{ border: 1px dashed {LINE}; border-radius: 12px; background: rgba(5,12,30,.6); padding: 22px; }}
[data-testid="stFileUploaderDropzoneInstructions"] span, [data-testid="stFileUploaderDropzoneInstructions"] small {{ font-family: {SANS} !important; }}

/* buttons */
.stButton button, .stDownloadButton button, [data-testid="stFormSubmitButton"] button {{
    border-radius: 999px; border: 1px solid {LINE}; background: transparent; color: {TEXT}; }}
.stApp button [data-testid="stMarkdownContainer"] p {{ font-family: {SANS} !important; font-weight: 600; letter-spacing: 1px; font-size: 14px; }}
[data-testid="stFormSubmitButton"] button, .st-key-xl_all button, .st-key-xl_one button {{
    background: {GOLD}; color: #10182c; border-color: {GOLD}; }}
[data-testid="stFormSubmitButton"] button p, .st-key-xl_all button p, .st-key-xl_one button p {{ color: #10182c !important; }}
[data-testid="stFormSubmitButton"] button {{ padding: 6px 30px; }}
[class*="st-key-view_"] button {{ border-color: {GOLD}; color: {GOLD}; min-height: 34px; padding: 0 14px; }}
[class*="st-key-view_"] button p {{ color: {GOLD} !important; font-size: 12px !important; }}
[class*="st-key-del_"] button {{ min-height: 34px; width: 34px; padding: 0; }}
[class*="st-key-del_"] button:hover {{ border-color: {RED}; color: {RED}; }}
.st-key-del_yes button {{ background: {RED}; border-color: {RED}; width: auto; }}

/* results */
.nm-th {{ font-family: {SANS}; font-size: 11px; font-weight: 600; letter-spacing: 1.6px; color: {MUTED}; text-transform: uppercase; }}
.nm-cell {{ font-family: {SANS}; font-size: 15px; line-height: 1.35; color: {TEXT}; }}
.nm-cell.m {{ color: {MUTED}; }}
.nm-st {{ display: inline-block; font-family: {SANS}; font-size: 11px; font-weight: 600; letter-spacing: 1.4px;
    padding: 3px 10px; border-radius: 999px; border: 1px solid; }}
.nm-st.done {{ color: #6fd39a; border-color: #2f7a52; }} .nm-st.queued {{ color: {MUTED}; border-color: {LINE}; }}
.nm-st.processing {{ color: {GOLD}; border-color: {GOLD}; }} .nm-st.failed {{ color: {RED}; border-color: {RED}; }}
.nm-rule {{ border-top: 1px solid {LINE}; }}
.nm-confirm {{ font-family: {SANS}; font-size: 15px; color: {TEXT}; }}
.nm-empty {{ font-family: {SANS}; color: {MUTED}; text-align: center; padding: 26px 0; }}

/* team */
.nm-team-h {{ font-family: {SANS}; font-weight: 700; font-size: 21px; color: {TEXT}; margin: 26px 0 12px; }}
.nm-team {{ display: grid; grid-template-columns: 1fr 1fr; gap: 22px; }}
.nm-card {{ display: flex; gap: 20px; align-items: center; background: rgba(15,29,61,.88); border: 1px solid {LINE};
    border-radius: 16px; padding: 18px 22px; position: relative; }}
.nm-card .num {{ position: absolute; top: 12px; right: 14px; width: 22px; height: 22px; border-radius: 50%;
    border: 1px solid {LINE}; color: {MUTED}; font-family: {SANS}; font-size: 11px; display: flex; align-items: center; justify-content: center; }}
.nm-face {{ width: 84px; height: 84px; border-radius: 10px; border: 1px solid {GOLD}; image-rendering: pixelated; flex: none; background: #16264d; }}
.nm-name {{ font-family: {SANS}; font-weight: 700; font-size: 26px; color: {TEXT}; line-height: 1.1; }}
.nm-meta {{ font-family: {SANS}; font-size: 15px; color: {MUTED}; margin-top: 4px; }}
.nm-foot {{ display: flex; justify-content: space-between; align-items: center; border-top: 1px solid {LINE};
    margin: 26px 0 10px; padding-top: 14px; font-family: {SANS}; font-size: 14px; color: {MUTED}; }}
.nm-foot .l {{ font-weight: 700; font-size: 20px; color: {TEXT}; }}
.nm-foot .r {{ letter-spacing: 2px; }}
</style>
"""


def head(title, right=""):
    r = f'<span class="n">{right}</span>' if right else ""
    return f'<div class="nm-h">{title}{r}</div>'


def topbar():
    return ('<div class="nm-top"><div class="nm-logo">NAMMA</div>'
            '<div class="nm-org"><div class="a">ROAD MONITOR</div><div class="b">Christ University · BCA</div></div>'
            '<div class="nm-tagline">Scan<i>·</i>Detect<i>·</i>Report</div></div>')


def hero():
    puff = pixels(PUFF, 6)
    return (
        '<div class="nm-hero">'
        + f'<div class="nm-sky">{pixels(SKYLINE, 8)}</div>'
        + '<div class="nm-stage"><div class="nm-ride">'
        + f'<div class="nm-auto">{pixels(AUTO, AUTO_PX)}</div>'
        + "".join(f'<div class="nm-puff p{i}">{puff}</div>' for i in (1, 2, 3))
        + '</div><div class="nm-namma">NAMMA</div></div>'
        + f'<div class="nm-road">{pixels(ROAD, 12, stretch=True)}</div>'
        + '<div class="nm-title">Road <b>Monitor.</b></div>'
        + '<div class="nm-sub">Bangalore road monitoring and detection</div>'
        + "</div>"
    )


CHECKS = [("Potholes", "#ff6b5e", "broken road"), ("Garbage", "#ffa94d", "dumps by the road"),
          ("No helmet", "#e07be0", "rider or pillion"), ("Wrong side", "#f2d64b", "against traffic"),
          ("Phone use", "#6fb6ff", "Maps OK, apps flagged")]


def about():
    items = "".join(f'<li><span class="dot" style="background:{c}"></span>{t}<span class="d">{d}</span></li>'
                    for t, c, d in CHECKS)
    return (head('What is this? <span class="nm-pill">Research</span>')
            + '<div class="nm-brief" style="margin-top:10px">Upload a road video or photo. The system scans it and '
            "marks every problem it finds, with a picture and the time it was seen. Google Maps on a rider's phone "
            "counts as navigation and is allowed; YouTube and other apps are flagged.</div>"
            + f'<ul class="nm-checks">{items}</ul>')


def team():
    def card(n, name, cls, photo):
        return (f'<div class="nm-card"><div class="num">{n}</div>{photo}<div>'
                f'<div class="nm-name">{name}</div><div class="nm-meta">Christ University · {cls}</div></div></div>')
    return ('<div class="nm-team-h">Made by</div><div class="nm-team">'
            + card(1, "Advaith Biju", "4 BCA B", face("advaith", FACE_A))
            + card(2, "Angel Mary Soni", "4 BCA A", face("angel", FACE_B))
            + "</div>")


FOOT = ('<div class="nm-foot"><span class="l">NAMMA</span>'
        '<span>"Better roads start with knowing where they break."</span>'
        '<span class="r">Research Day 2026</span></div>')
