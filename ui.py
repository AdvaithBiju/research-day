"""Look of the app: pixel-art Bangalore road theme (NAMMA header with a riding auto,
retro windows with an X title bar). Only HTML/CSS here; app.py holds the logic."""
import base64
import functools
import io
import os
import random

PAL = {
    "K": "#141414", "Y": "#f7c41a", "G": "#1f8a3c", "g": "#156b2d", "W": "#9fd8ef",
    "D": "#2b2b33", "B": "#8a4b2a", "T": "#232323", "H": "#9a9a9a", "L": "#fff6a8",
    "R": "#e0312b", "S": "#7d7d7d", "s": "#bdbdbd", "w": "#f2f2f2", "N": "#5b5b66",
    "P": "#7a4fb5", "p": "#a77be0", "C": "#c98b5c", "c": "#a86d43",
    "h": "#1c1410", "E": "#3a2a20", "e": "#ffffff", "M": "#5a2e2e", "u": "#2d5fa8",
}

AUTO_PAL = {
    "K": "#141414", "G": "#2fa84f", "g": "#1a7a36", "a": "#6fd07f", "Y": "#f7c41a", "y": "#c98f10",
    "W": "#9fd8ef", "T": "#2c3338", "H": "#a9b2b8", "L": "#fff6a8", "R": "#e0312b", "S": "#7d7d7d",
    "B": "#8a4b2a", "O": "#f08a2c",
}

# Our own drawing: open-sided Bangalore auto facing left.
AUTO = [
    "....................KKKKKKKKKKKKKKKKKKKKKKKK................",
    "................KKKKYYYYYYYYYYYYYYYYYYYYYYYYKKK.............",
    "..............KKYYyyyyyyyyyyyyyyyyyyyyyyyyyYYYYKK...........",
    ".............KYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYK..........",
    "............KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKYYyYYYYYK.........",
    "............KKKKKK...........K...........KYYyYYYYyYK........",
    "...........KKKWWWK...........K...........KYYyYYYYyYYK.......",
    "...........KKWWWK............K...........KYYyYYYYyYYK.......",
    "...........KKWWWK............K...........KYYyYYYYYyYYK......",
    "..........KKWWWWK............K...........KYYyYYYYYyYYK......",
    "..........KKWWWK.............K...........KYYYyYYYYyYYYK.....",
    ".........KKKWWWK.............K............KYYyYYYYyYYYK.....",
    ".........OOWWWWK.............K............KYYyYYYYyYYYK.....",
    ".........OOWWWWK...KK........K............KYYyYYYYYyYYK.....",
    "........KKWWWWK....KK........K............KYYyYYYYYyYYYK....",
    "........KKKKKKKK..KKK........K.......KKKKKKYYyYYYYYyYYYK....",
    "......KKKGGGGGGKKK...........K.......KBBBBKYYYYYYYYYYYYK....",
    ".....KLLKaGGGGgK.............K......KBBBBBKKKKKKKKKKKKKK....",
    "....KLLLLKGGGGgK....KKK......K......KBBBBBKaaaaaaaaaaaK.....",
    "....KLLLLKGGGGgK....KBK......K......KBBBBBKGGGGGGGGGGGGK....",
    ".....KLLKGGGGGgGK...KBK......K.....KBBBBBBKGGGGGGGGGGGGKKK..",
    "......KKaGGGGGGgK...KBKKKKKK.....KKKKKKKKKGKKKKKGGGGGGGKRK..",
    "......KGaGGGGGGgK...KBBBBBBK.....KaaaaaaaKKgggggKKGGGGGKRK..",
    "....KKKKKKKKKGGgK...KBBBBBBK....KGGGGGGGKgggggggggKGGGGKKK..",
    "..KKaaaaaaaaGKGgK..KBBBBBBBK....KGGGGGGKgggggggggggKGGGK....",
    ".KGGGGKKKKKGGGKGK..KBBBBBBBK...KGGGGGGKggggKKKKKggggKGGK....",
    ".KGGGKTTTTTKGGGKGK.KBBBBBBBK...KGGGGGGKgggKTTTTTKgggKGGK....",
    ".KKKKTTTTTTTKGGKGK.KBBBBBBBK...KGGGGGKgggKTTTTTTTKgggKGK....",
    "...KTTTSSSTTTKKKKKKKKKKKKKKKKKKKKKgggKggKTTTSSSTTTKggKGK....",
    "...KTTSHHHSTTKKGGGGGGGGGGGGGGGGGGKgggKKKKTTSHHHSTTKKKKK.....",
    "...KTTSHHHSTTKKggggggggggggggggggKKKKKKKKTTSHHHSTTKKSSSSSSS.",
    "...KTTSHHHSTTKKKKKKKKKKKKKKKKKKKKK......KTTSHHHSTTK.SSSSSSS.",
    "...KTTTSSSTTTK..........................KTTTSSSTTTK.........",
    "....KTTTTTTTK............................KTTTTTTTK..........",
    ".....KTTTTTK..............................KTTTTTK...........",
    "......KKKKK................................KKKKK............",
]

PUFF = [
    "..ssss..",
    ".swwwws.",
    "swwwwwws",
    "swwwwwws",
    ".swwwws.",
    "..ssss..",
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


def pixels(rows, px, cls="", stretch=False, pal=PAL):
    w = max(len(r) for r in rows)
    out = [f'<svg class="{cls}" xmlns="http://www.w3.org/2000/svg" width="{w*px}" height="{len(rows)*px}" '
           f'viewBox="0 0 {w} {len(rows)}" shape-rendering="crispEdges"'
           + (' preserveAspectRatio="none"' if stretch else "") + ">"]
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in pal:
                out.append(f'<rect x="{x}" y="{y}" width="1.02" height="1.02" fill="{pal[ch]}"/>')
    out.append("</svg>")
    svg = "".join(out).replace(f'class="{cls}" ', "")
    b64 = base64.b64encode(svg.encode()).decode()
    return (f'<img class="{cls}" src="data:image/svg+xml;base64,{b64}" width="{w*px}" height="{len(rows)*px}" '
            'style="image-rendering: pixelated" alt="">')


@functools.lru_cache(maxsize=1)
def city():
    """Daytime city backdrop drawn on a small grid: sky, clouds, two layers of buildings. Data URI."""
    from PIL import Image, ImageDraw
    w, h = 800, 112
    im = Image.new("RGB", (w, h), "#5cc3f2")
    d = ImageDraw.Draw(im)
    rnd = random.Random(7)
    d.rectangle((0, 62, w, h), fill="#7fd2f6")

    def cloud(x, y, size):
        puffs = [(0, 0, 9), (9, -5, 11), (21, -8, 13), (34, -4, 11), (45, 0, 8)]
        m = Image.new("L", (w, h), 0)
        md = ImageDraw.Draw(m)
        for px, py, r in puffs:
            cx, cy, r = x + px * size, y + py * size, r * size
            md.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
        base = int(y + 5 * size)
        md.rectangle((0, base, w, h), fill=0)       # flat bottom
        im.paste("#ffffff", (0, 0), m)
        md.rectangle((0, 0, w, base - 3), fill=0)
        im.paste("#d5ecf7", (0, 0), m)              # shaded underside

    for x, y, k in ((60, 34, .8), (176, 38, 1.0), (262, 24, .55), (352, 40, .8), (470, 24, .6), (548, 38, 1.0), (690, 30, .7)):
        cloud(x, y, k)

    def block(x, top, bw, wall, lit, side):
        d.rectangle((x, top, x + bw, h), fill=wall)
        d.rectangle((x + bw - 2, top, x + bw, h), fill=side)
        for wy in range(top + 4, h - 22, 5):
            for wx in range(x + 3, x + bw - 6, 7):
                if rnd.random() < .6:
                    d.line((wx, wy, wx + rnd.choice((2, 4)), wy), fill=lit)

    x = -4
    while x < w:                                   # far layer, pale
        bw = rnd.randint(16, 28)
        block(x, rnd.randint(48, 68), bw, "#8fc1d6", "#a9d3e4", "#84b6cc")
        x += bw + rnd.randint(0, 5)
    x = -6
    while x < w:                                   # near layer, taller and darker
        bw, top = rnd.randint(20, 32), rnd.randint(28, 66)
        wall, side = "#6c9db3", "#5f8fa5"
        block(x, top, bw, wall, "#8bb9cc", side)
        kind = rnd.randrange(4)
        if kind == 0:                              # stepped top
            d.rectangle((x + 4, top - 4, x + bw - 5, top), fill=wall)
            d.rectangle((x + 8, top - 7, x + bw - 9, top - 4), fill=wall)
        elif kind == 1:                            # antenna
            d.line((x + bw // 2, top - 12, x + bw // 2, top), fill=side)
        x += bw + rnd.randint(2, 12)
    d.rectangle((0, h - 16, w, h), fill="#6c9db3")  # haze joining the buildings at street level
    d.rectangle((0, h - 5, w, h), fill="#56808f")   # kerb wall
    for x in range(0, w, 18):
        d.line((x, h - 5, x, h), fill="#466b79")
    return data_uri(im)


def data_uri(im):
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


ROAD_PX, ROAD_ROWS = 3, 70


@functools.lru_cache(maxsize=1)
def road():
    """Two-lane road seen from the side: red earth and bushes, white edge lines, yellow centre
    line, worn asphalt and a few potholes. Wide enough for a 2400 px screen. Data URI."""
    from PIL import Image, ImageDraw
    w, h = 800, ROAD_ROWS
    top, bot = 10, 58                               # asphalt rows
    rnd = random.Random(3)
    im = Image.new("RGB", (w, h), "#a8482f")
    d = ImageDraw.Draw(im)

    def streaks(y0, y1, n, colours, lo, hi):
        for _ in range(n):
            x, y = rnd.randrange(w), rnd.randint(y0, y1)
            d.line((x, y, x + rnd.randint(lo, hi), y), fill=rnd.choice(colours))

    streaks(0, top - 4, 130, ["#8f3826", "#bd5a3a", "#c96c45"], 5, 26)
    streaks(bot + 4, h - 1, 190, ["#8f3826", "#bd5a3a", "#7d2f20"], 5, 30)
    for y0, y1 in ((top - 3, top - 1), (bot + 1, bot + 3)):      # sandy shoulders
        d.rectangle((0, y0, w, y1), fill="#d9b27c")
        streaks(y0, y1, 90, ["#c79c66", "#e8c894"], 4, 16)
    d.rectangle((0, top, w, bot), fill="#41434f")
    streaks(top + 1, bot - 1, 330, ["#3a3c47", "#494b58", "#3d3f4b"], 6, 40)
    d.line((0, top, w, top), fill="#2d2f39")
    d.line((0, bot, w, bot), fill="#2d2f39")
    for y in (top + 3, bot - 3):                                  # edge lines, slightly worn
        d.line((0, y, w, y), fill="#d8dade")
        for _ in range(26):
            x = rnd.randrange(w)
            d.line((x, y, x + rnd.randint(1, 4), y), fill="#8b8e99")
    mid = top + 19
    for x in range(6, w, 34):                                     # centre line
        d.rectangle((x, mid, x + 21, mid + 1), fill="#f2b632")
    for x, y, r in ((232, 44, 11), (566, 25, 9), (606, 46, 12), (120, 24, 8)):
        d.ellipse((x - r, y - 4, x + r, y + 4), fill="#5b5e6b")   # broken rim
        d.ellipse((x - r + 2, y - 3, x + r - 2, y + 3), fill="#22232b")
        d.ellipse((x - r + 5, y, x + r - 4, y + 2), fill="#343642")

    def bush(x, base, r):
        for dx, dy, k in ((-r, 0, .6), (0, -1, 1), (r, 0, .65)):
            q = r * k
            d.ellipse((x + dx - q, base + dy - q, x + dx + q, base + dy + q * .6), fill="#3f8a3a")
            d.ellipse((x + dx - q * .7, base + dy - q * .9, x + dx + q * .4, base + dy), fill="#63b04c")
    for _ in range(15):
        bush(rnd.randrange(w), 4, rnd.randint(3, 4))
    for _ in range(13):
        bush(rnd.randrange(w), h - 4, rnd.randint(3, 4))
    return data_uri(im)


def pixel_photo(path, size=24, px=6):
    """A real photo shrunk to size x size blocks and shown with hard pixel edges."""
    from PIL import Image
    with Image.open(path) as im:
        im = im.convert("RGB")
        s = min(im.size)
        im = im.crop(((im.width - s) // 2, (im.height - s) // 2, (im.width + s) // 2, (im.height + s) // 2))
        im = im.resize((size, size), Image.BILINEAR).quantize(24).convert("RGB")
        im = im.resize((size * px, size * px), Image.NEAREST)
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
AUTO_PX = 9
AUTO_W, AUTO_H = len(AUTO[0]) * AUTO_PX, len(AUTO) * AUTO_PX
ROAD_H = ROAD_ROWS * ROAD_PX
STAGE_H, AUTO_BOTTOM = 530, 60   # the auto's wheels stand in the near lane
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
.nm-stage {{ position: relative; height: {STAGE_H}px; }}
.nm-city, .nm-road {{ position: absolute; left: 0; right: 0; image-rendering: pixelated; }}
.nm-city {{ top: 0; bottom: {ROAD_H}px; background: url("{city()}") center bottom / auto 336px repeat-x; }}
.nm-road {{ bottom: 0; height: {ROAD_H}px; background: url("{road()}") center bottom / auto {ROAD_H}px repeat-x; }}
.nm-shadow {{ position: absolute; left: 3%; right: 5%; bottom: -5px; height: 18px; background: rgba(15,16,24,.55); }}
.nm-ride {{ position: absolute; left: 50%; bottom: {AUTO_BOTTOM}px; width: {AUTO_W}px; height: {AUTO_H}px; margin-left: -{AUTO_W // 2}px;
    animation: nm-ride 7s 0.8s 1 both; }}
.nm-auto {{ position: relative; animation: nm-bob 0.24s steps(2) infinite; }}
.nm-auto img {{ display: block; }}
@keyframes nm-ride {{
  0%     {{ transform: translateX(0); animation-timing-function: cubic-bezier(.5, 0, 1, .6); }}
  42%    {{ transform: translateX(-2600px); }}
  42.1%  {{ transform: translateX(2600px); animation-timing-function: cubic-bezier(0, .5, .35, 1); }}
  88%    {{ transform: translateX(0); }}
  100%   {{ transform: translateX(0); }}
}}
@keyframes nm-bob {{ 0% {{ transform: translateY(0); }} 100% {{ transform: translateY(-2px); }} }}
.nm-puff {{ position: absolute; left: {58 * AUTO_PX}px; top: {26 * AUTO_PX}px; opacity: 0; animation: nm-puff 1.6s linear infinite; }}
.nm-puff.p2 {{ animation-delay: .55s; }}
.nm-puff.p3 {{ animation-delay: 1.1s; }}
@keyframes nm-puff {{ 0% {{ transform: translate(0,0) scale(.6); opacity: .9; }} 100% {{ transform: translate(60px,-80px) scale(1.5); opacity: 0; }} }}
.nm-namma {{ position: absolute; left: 0; right: 0; top: {STAGE_H - AUTO_BOTTOM - AUTO_H + 10 * AUTO_PX}px; text-align: center; z-index: 3;
    font-family: {SANS}; font-weight: 700; font-size: 104px; line-height: 1; letter-spacing: 2px; color: {TEXT};
    text-shadow: 4px 0 {NAVY}, -4px 0 {NAVY}, 0 4px {NAVY}, 0 -4px {NAVY}, 3px 3px {NAVY}, -3px -3px {NAVY},
                 3px -3px {NAVY}, -3px 3px {NAVY}, 0 9px 0 {NAVY}; }}
.nm-title {{ text-align: center; font-family: {SANS}; font-weight: 700; font-size: 46px; line-height: 1.1; color: {TEXT};
    padding: 22px 0 4px; }}
.nm-title b {{ color: {GOLD}; }}
.nm-sub {{ text-align: center; font-family: {SANS}; font-size: 17px; color: {MUTED}; padding-bottom: 24px; }}
@media (prefers-reduced-motion: reduce) {{ .nm-ride, .nm-auto, .nm-puff {{ animation: none; }} }}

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
        + '<div class="nm-stage"><div class="nm-city"></div><div class="nm-road"></div>'
        + '<div class="nm-ride"><div class="nm-shadow"></div>'
        + f'<div class="nm-auto">{pixels(AUTO, AUTO_PX, pal=AUTO_PAL)}</div>'
        + "".join(f'<div class="nm-puff p{i}">{puff}</div>' for i in (1, 2, 3))
        + '</div><div class="nm-namma">NAMMA</div></div>'
        + '<div class="nm-title">Road <b>Monitor.</b></div>'
        + '<div class="nm-sub">Bangalore road monitoring and detection</div>'
        + "</div>"
    )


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
