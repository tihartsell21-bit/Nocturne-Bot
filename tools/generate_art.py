#!/usr/bin/env python3
"""Generate Eridian's cover art, character cards and app icons.

Renders HTML/CSS through headless Chromium, so the whole visual system is
reproducible from source: change a colour or a motif here, re-run, and every
asset regenerates consistently.

    python3 tools/generate_art.py

Outputs:
    api/static/series/<slug>/cover.jpg      series covers (1080x1620)
    api/static/series/<slug>/ep-NN.jpg      episode cards (540x960)
    api/static/characters/<key>.png         chat avatars (512x512)
    mobile/assets/*.png                     app icon, adaptive icon, splash
    docs/store/feature-graphic.png          Play listing feature graphic

Fonts are Google Fonts (SIL Open Font License), cached on first run into
tools/.fontcache/ rather than vendored.

Requires: pip install playwright  (the browser binary is already on the image)
"""

import json
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONT_CACHE = Path(__file__).resolve().parent / ".fontcache"

CHROME_CANDIDATES = [
    "/opt/pw-browsers/chromium-1194/chrome-linux/chrome",
    "/usr/bin/chromium",
    "/usr/bin/google-chrome",
]

FONT_SPECS = [
    "Playfair+Display:ital,wght@0,500;0,700;0,900;1,500",
    "Cormorant+Garamond:ital,wght@0,300;0,600;1,300",
    "Inter:wght@400;500;700",
]

UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

INK = "#0B0A0F"

# Each series carries its own light. The accent matches the character's accent
# in api/characters.py so a series and its chat read as the same world.
SERIES = [
    {
        "slug": "sweet-like-cyanide",
        "title": "Sweet Like<br>Cyanide",
        "tagline": "He was the safest place she'd ever been.<br>That was the trap.",
        "accent": "#B5303A",
        "glow": "#E8574F",
        "warm": "#E0A05A",
        "motif": "bloom",
        "episodes": 12,
    },
    {
        "slug": "the-long-way-back",
        "title": "The Long<br>Way Back",
        "tagline": "The body came home.<br>The rest is still catching up.",
        "accent": "#4A5D4E",
        "glow": "#8FA88C",
        "warm": "#C8B78A",
        "motif": "ridge",
        "episodes": 11,
    },
    {
        "slug": "confession-hour",
        "title": "Confession<br>Hour",
        "tagline": "Every word weighed against<br>everything he swore to be.",
        "accent": "#3C4A6B",
        "glow": "#7B93C4",
        "warm": "#D9C48F",
        "motif": "arch",
        "episodes": 11,
    },
    {
        "slug": "the-silence-between",
        "title": "The Silence<br>Between",
        "tagline": "He says almost nothing.<br>She hears all of it.",
        "accent": "#5B4A6B",
        "glow": "#9B84B5",
        "warm": "#C9A9C4",
        "motif": "grain",
        "episodes": 10,
    },
    {
        "slug": "house-of-eridian",
        "title": "House of<br>Eridian",
        "tagline": "Every door in this house opens<br>onto someone's undoing.",
        "accent": "#8A6A2F",
        "glow": "#D4A94A",
        "warm": "#F0D89B",
        "motif": "door",
        "episodes": 7,
    },
]

CHARACTERS = [
    {"key": "caleb", "name": "Caleb", "initial": "C", "accent": "#B5303A", "glow": "#E8574F"},
    {"key": "gabriel", "name": "Gabriel", "initial": "G", "accent": "#4A5D4E", "glow": "#8FA88C"},
    {"key": "silas", "name": "Silas", "initial": "S", "accent": "#3C4A6B", "glow": "#7B93C4"},
    {"key": "kael", "name": "Kael", "initial": "K", "accent": "#5B4A6B", "glow": "#9B84B5"},
]

# Episode titles, so each card in the feed reads as its own moment.
EPISODES = {
    "sweet-like-cyanide": [
        "Last Call", "The Regular", "Nothing to Order", "Closing Time",
        "What He Doesn't Say", "The Back Room", "A Name, Finally",
        "Rain on the Window", "The Thing About Loyalty", "Her Turn to Wait",
        "What She Already Knew", "Sweet Like Cyanide",
    ],
    "the-long-way-back": [
        "End of the Road", "The Porch Light", "Facing the Door", "Six Miles Out",
        "What the Scars Aren't", "The Storm Week", "He Doesn't Explain",
        "One Night She Doesn't Ask", "The Sound of a Truck at 2 AM",
        "Ground He'd Defend", "The Long Way Back",
    ],
    "confession-hour": [
        "Six O'Clock", "The Empty Pew", "Bless Me, Father", "What He Doesn't Absolve",
        "The Rosary", "A Breath Too Long", "The Almost",
        "He Reads the Same Page Nine Times", "She Stops Coming",
        "The Week He Waits", "Confession Hour",
    ],
    "the-silence-between": [
        "The Workshop", "Forty Words", "He Doesn't Look Up", "Sanding It Down",
        "The First Question", "What the Quiet Costs", "She Says It First",
        "Still Nothing", "The Answer He Was Building", "The Silence Between",
    ],
    "house-of-eridian": [
        "The Invitation", "East Wing", "The Architect's Study", "Guest Room Nine",
        "What the House Remembers", "The Locked Floor", "Checkout",
    ],
}


# --------------------------------------------------------------- fonts


def ensure_fonts() -> str:
    """Download the latin subsets once, return @font-face CSS pointing at them."""
    FONT_CACHE.mkdir(exist_ok=True)
    manifest_path = FONT_CACHE / "manifest.json"

    if manifest_path.exists():
        faces = json.loads(manifest_path.read_text())
        if all((FONT_CACHE / f["file"]).exists() for f in faces):
            return _face_css(faces)

    css = ""
    for spec in FONT_SPECS:
        url = f"https://fonts.googleapis.com/css2?family={spec}&display=swap"
        request = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(request) as response:
            css += response.read().decode()

    faces = []
    blocks = re.split(r"/\*\s*([a-z0-9\-\[\]]+)\s*\*/", css)
    for i in range(1, len(blocks), 2):
        subset, body = blocks[i], blocks[i + 1]
        if subset != "latin":
            continue
        family = re.search(r"font-family:\s*'([^']+)'", body)
        url_match = re.search(r"url\((https://fonts\.gstatic\.com[^)]+)\)", body)
        if not (family and url_match):
            continue
        weight = re.search(r"font-weight:\s*(\d+)", body)
        style = re.search(r"font-style:\s*(\w+)", body)
        face = {
            "family": family.group(1),
            "weight": weight.group(1) if weight else "400",
            "style": style.group(1) if style else "normal",
        }
        face["file"] = (
            f"{face['family'].replace(' ', '')}-{face['weight']}"
            f"{'i' if face['style'] == 'italic' else ''}.woff2"
        )
        with urllib.request.urlopen(url_match.group(1)) as response:
            (FONT_CACHE / face["file"]).write_bytes(response.read())
        faces.append(face)

    manifest_path.write_text(json.dumps(faces, indent=1))
    print(f"cached {len(faces)} font faces")
    return _face_css(faces)


def _face_css(faces) -> str:
    return "\n".join(
        f"@font-face{{font-family:'{f['family']}';font-style:{f['style']};"
        f"font-weight:{f['weight']};src:url('file://{FONT_CACHE / f['file']}') format('woff2');}}"
        for f in faces
    )


# ----------------------------------------------------------------- css

GRAIN = (
    "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E"
    "%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='4' stitchTiles='stitch'/%3E"
    "%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E\")"
)

BASE_CSS = f"""
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:100%;height:100%;background:{INK};overflow:hidden}}
.frame{{position:relative;width:100%;height:100%;overflow:hidden;background:{INK}}}
/* Film grain. Overlay blending keeps it in the shadows instead of hazing
   the whole image. */
.grain{{position:absolute;inset:-50%;background-image:{GRAIN};
  opacity:.16;mix-blend-mode:overlay;pointer-events:none}}
.vignette{{position:absolute;inset:0;pointer-events:none;
  background:radial-gradient(125% 92% at 50% 40%,transparent 44%,rgba(0,0,0,.34) 80%,rgba(0,0,0,.7) 100%)}}
.motif{{position:absolute;inset:0;overflow:hidden}}
"""


def motif_html(series: dict) -> str:
    """Each series gets an abstract light study rather than a stock photo."""
    accent, glow, warm = series["accent"], series["glow"], series["warm"]
    kind = series["motif"]

    if kind == "bloom":
        # Spilled light through liquid: overlapping washes and one hard bar line.
        return f"""
        <div class="motif">
          <div style="position:absolute;inset:0;background:
            radial-gradient(54% 40% at 27% 46%, {glow}b0 0%, transparent 64%),
            radial-gradient(48% 36% at 73% 33%, {accent}d0 0%, transparent 66%),
            radial-gradient(34% 24% at 52% 40%, {warm}88 0%, transparent 68%),
            radial-gradient(78% 50% at 50% 82%, {accent}44 0%, transparent 74%)"></div>
          <div style="position:absolute;left:-10%;right:-10%;top:40%;height:3px;
            background:linear-gradient(90deg,transparent,{warm}dd 30%,#fff 50%,{warm}dd 70%,transparent);
            filter:blur(.6px)"></div>
          <div style="position:absolute;left:-10%;right:-10%;top:40%;height:190px;
            background:linear-gradient(180deg,{warm}44,transparent);filter:blur(30px)"></div>
        </div>"""

    if kind == "ridge":
        # Cold dawn behind a black ridge line.
        return f"""
        <div class="motif">
          <div style="position:absolute;inset:0;background:
            linear-gradient(180deg, {INK} 4%, {accent}77 36%, {glow}7a 54%, {warm}44 62%, {INK} 78%)"></div>
          <div style="position:absolute;left:50%;top:57%;width:210px;height:210px;
            transform:translate(-50%,-50%);border-radius:50%;
            background:radial-gradient(circle,{warm}dd 0%,{warm}55 42%,transparent 70%);
            filter:blur(6px)"></div>
          <div style="position:absolute;left:-14%;right:-14%;top:60%;height:60%;
            background:{INK};border-radius:52% 48% 0 0 / 22% 26% 0 0"></div>
          <div style="position:absolute;left:-24%;right:-4%;top:66%;height:44%;
            background:#07060A;border-radius:60% 40% 0 0 / 26% 18% 0 0;opacity:.95"></div>
        </div>"""

    if kind == "arch":
        # A window of cold light, and the spill it throws on the floor.
        return f"""
        <div class="motif">
          <div style="position:absolute;inset:0;background:
            radial-gradient(70% 50% at 50% 34%, {accent}3a 0%, transparent 70%)"></div>
          <div style="position:absolute;left:50%;top:14%;width:40%;height:52%;
            transform:translateX(-50%);border-radius:50% 50% 0 0 / 42% 42% 0 0;
            background:linear-gradient(180deg,{glow}ee 0%,{glow}88 42%,{accent}44 100%);
            filter:blur(.5px);box-shadow:0 0 120px 30px {glow}33"></div>
          <div style="position:absolute;left:50%;top:14%;width:40%;height:52%;
            transform:translateX(-50%);border-radius:50% 50% 0 0 / 42% 42% 0 0;
            background:linear-gradient(90deg,transparent 48.4%,{INK}cc 48.4%,{INK}cc 51.6%,transparent 51.6%)"></div>
          <div style="position:absolute;left:50%;top:66%;width:74%;height:26%;
            transform:translateX(-50%);
            clip-path:polygon(30% 0,70% 0,100% 100%,0 100%);
            background:linear-gradient(180deg,{glow}55,transparent);filter:blur(14px)"></div>
        </div>"""

    if kind == "grain":
        # Vertical grain — rain, woodgrain, a held breath — broken by one band.
        return f"""
        <div class="motif">
          <div style="position:absolute;inset:0;background:
            radial-gradient(86% 62% at 50% 38%, {accent}aa 0%, transparent 74%),
            radial-gradient(40% 26% at 50% 30%, {glow}55 0%, transparent 70%)"></div>
          <div style="position:absolute;inset:0;opacity:.72;background:
            repeating-linear-gradient(90deg,{glow}00 0 7px,{glow}99 7px 8px,{glow}00 8px 19px)"></div>
          <div style="position:absolute;left:0;right:0;top:44%;height:13%;
            background:{INK};box-shadow:0 0 60px 40px {INK}"></div>
          <div style="position:absolute;left:0;right:0;top:44%;height:1px;
            background:linear-gradient(90deg,transparent,{warm}aa,transparent)"></div>
        </div>"""

    # door
    return f"""
    <div class="motif">
      <div style="position:absolute;inset:0;background:
        radial-gradient(60% 44% at 50% 40%, {accent}44 0%, transparent 72%)"></div>
      <div style="position:absolute;left:50%;top:18%;width:34%;height:46%;
        transform:translateX(-50%);border-radius:50% 50% 0 0 / 30% 30% 0 0;
        background:linear-gradient(180deg,{warm}ff 0%,{glow}cc 46%,{accent}77 100%);
        box-shadow:0 0 140px 40px {glow}44"></div>
      <div style="position:absolute;left:50%;top:62%;width:86%;height:30%;
        transform:translateX(-50%);clip-path:polygon(33% 0,67% 0,100% 100%,0 100%);
        background:linear-gradient(180deg,{glow}66,transparent);filter:blur(16px)"></div>
    </div>"""


# ------------------------------------------------------------- layouts


def cover_html(series: dict, font_css: str) -> str:
    return f"""<html><head><meta charset="utf-8"><style>{font_css}{BASE_CSS}
    .wrap{{position:absolute;inset:0;display:flex;flex-direction:column;
      justify-content:flex-end;padding:78px 74px 74px}}
    .kicker{{position:absolute;top:74px;left:74px;font-family:Inter;font-size:19px;
      font-weight:500;letter-spacing:.42em;color:#ffffffb0;text-transform:uppercase}}
    h1{{font-family:'Playfair Display';font-weight:900;font-size:124px;line-height:.92;
      color:#fff;letter-spacing:-.025em;text-shadow:0 6px 44px rgba(0,0,0,.6)}}
    .tag{{font-family:'Cormorant Garamond';font-style:italic;font-weight:300;
      font-size:44px;line-height:1.32;color:#ffffffd0;margin-top:34px}}
    .rule{{height:1px;background:linear-gradient(90deg,{series['warm']}cc,transparent);
      margin:52px 0 26px}}
    .foot{{display:flex;justify-content:space-between;align-items:baseline;
      font-family:Inter;font-size:19px;font-weight:500;letter-spacing:.3em;
      color:#ffffff8c;text-transform:uppercase}}
    </style></head><body><div class="frame">
      {motif_html(series)}
      <div class="grain"></div><div class="vignette"></div>
      <div class="kicker">Eridian House</div>
      <div class="wrap">
        <h1>{series['title']}</h1>
        <div class="tag">{series['tagline']}</div>
        <div class="rule"></div>
        <div class="foot"><span>{series['episodes']} Episodes</span><span>Original</span></div>
      </div>
    </div></body></html>"""


def episode_html(series: dict, number: int, title: str, font_css: str) -> str:
    return f"""<html><head><meta charset="utf-8"><style>{font_css}{BASE_CSS}
    .wrap{{position:absolute;inset:0;display:flex;flex-direction:column;
      justify-content:flex-end;padding:44px 42px 46px}}
    .num{{position:absolute;top:40px;left:42px;font-family:'Playfair Display';
      font-weight:900;font-size:74px;color:#ffffff2e;line-height:1}}
    .kicker{{font-family:Inter;font-size:12px;font-weight:700;letter-spacing:.34em;
      color:{series['warm']};text-transform:uppercase;margin-bottom:14px}}
    h2{{font-family:'Playfair Display';font-weight:700;font-size:46px;line-height:1.06;
      color:#fff;letter-spacing:-.015em;text-shadow:0 4px 26px rgba(0,0,0,.55)}}
    .series{{font-family:'Cormorant Garamond';font-style:italic;font-size:25px;
      color:#ffffffa8;margin-top:16px}}
    </style></head><body><div class="frame">
      {motif_html(series)}
      <div class="grain"></div><div class="vignette"></div>
      <div class="num">{number:02d}</div>
      <div class="wrap">
        <div class="kicker">Episode {number}</div>
        <h2>{title}</h2>
        <div class="series">{series['title'].replace('<br>', ' ')}</div>
      </div>
    </div></body></html>"""


def avatar_html(character: dict, font_css: str) -> str:
    return f"""<html><head><meta charset="utf-8"><style>{font_css}{BASE_CSS}
    .ring{{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;
      background:
        radial-gradient(70% 70% at 34% 26%, {character['glow']}88 0%, transparent 68%),
        radial-gradient(90% 90% at 70% 82%, {character['accent']}cc 0%, {INK} 76%)}}
    .initial{{font-family:'Playfair Display';font-weight:900;font-size:268px;color:#fff;
      opacity:.94;letter-spacing:-.03em;text-shadow:0 10px 50px rgba(0,0,0,.55);
      transform:translateY(-6px)}}
    </style></head><body><div class="frame">
      <div class="ring"><div class="initial">{character['initial']}</div></div>
      <div class="grain"></div>
      <div class="vignette" style="opacity:.7"></div>
    </div></body></html>"""


def mark_svg(scale: float = 1.0, mono: bool = False) -> str:
    """The Eridian mark: a lit doorway. It has to read at 48px."""
    warm, glow, accent = ("#fff", "#fff", "#fff") if mono else ("#F0D89B", "#D4A94A", "#8A6A2F")
    return f"""
    <div style="position:relative;width:{300 * scale}px;height:{300 * scale}px;
      display:flex;align-items:flex-end;justify-content:center">
      <div style="position:absolute;left:50%;bottom:{34 * scale}px;
        transform:translateX(-50%);width:{150 * scale}px;height:{212 * scale}px;
        border-radius:50% 50% 0 0 / 34% 34% 0 0;
        background:linear-gradient(180deg,{warm} 0%,{glow} 52%,{accent} 100%);
        box-shadow:0 0 {60 * scale}px {14 * scale}px {glow}55"></div>
      <div style="position:absolute;left:50%;bottom:{34 * scale}px;
        transform:translateX(-50%);width:{150 * scale}px;height:{212 * scale}px;
        border-radius:50% 50% 0 0 / 34% 34% 0 0;
        background:linear-gradient(90deg,transparent 46.5%,{'#0B0A0F' if not mono else '#00000000'} 46.5%,
          {'#0B0A0F' if not mono else '#00000000'} 53.5%,transparent 53.5%)"></div>
    </div>"""


def icon_html(font_css: str, transparent=False, mono=False, scale=1.0) -> str:
    bg = (
        "transparent"
        if transparent
        else f"radial-gradient(75% 60% at 50% 34%, #1C1725 0%, {INK} 72%)"
    )
    return f"""<html><head><meta charset="utf-8"><style>{font_css}{BASE_CSS}
    html,body{{background:{'transparent' if transparent else INK}}}
    .frame{{background:{bg};display:flex;align-items:center;justify-content:center}}
    </style></head><body><div class="frame">
      {mark_svg(scale, mono)}
      {'' if transparent else '<div class="grain" style="opacity:.1"></div>'}
    </div></body></html>"""


def icon_bg_html(font_css: str) -> str:
    return f"""<html><head><meta charset="utf-8"><style>{font_css}{BASE_CSS}
    .frame{{background:radial-gradient(80% 70% at 50% 36%, #1C1725 0%, {INK} 74%)}}
    </style></head><body><div class="frame"><div class="grain" style="opacity:.12"></div></div></body></html>"""


def feature_html(font_css: str) -> str:
    return f"""<html><head><meta charset="utf-8"><style>{font_css}{BASE_CSS}
    .frame{{display:flex;align-items:center;padding:0 62px;
      background:radial-gradient(60% 130% at 78% 50%, #24192a 0%, {INK} 70%)}}
    .copy{{flex:1}}
    .word{{font-family:'Playfair Display';font-weight:900;font-size:84px;color:#fff;
      letter-spacing:.16em}}
    .tag{{font-family:'Cormorant Garamond';font-style:italic;font-size:33px;
      color:#ffffffc4;margin-top:14px}}
    .rule{{height:1px;width:150px;background:linear-gradient(90deg,#D4A94A,transparent);
      margin-top:24px}}
    .mark{{width:300px;display:flex;justify-content:center}}
    </style></head><body><div class="frame">
      <div class="copy">
        <div class="word">ERIDIAN</div>
        <div class="tag">Short dramas. And the men in them.</div>
        <div class="rule"></div>
      </div>
      <div class="mark">{mark_svg(0.86)}</div>
      <div class="grain" style="opacity:.12"></div>
    </div></body></html>"""


# ------------------------------------------------------------- render


def main() -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("playwright is not installed. Run: pip install playwright")
        return 1

    chrome = next((c for c in CHROME_CANDIDATES if Path(c).exists()), None)
    if chrome is None and shutil.which("chromium"):
        chrome = shutil.which("chromium")
    if chrome is None:
        print("No Chromium binary found. Set one in CHROME_CANDIDATES.")
        return 1

    font_css = ensure_fonts()
    static = ROOT / "api" / "static"
    assets = ROOT / "mobile" / "assets"
    store = ROOT / "docs" / "store"
    (static / "characters").mkdir(parents=True, exist_ok=True)
    store.mkdir(parents=True, exist_ok=True)

    written = 0
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome)

        def shot(html, path, width, height, jpeg=False, transparent=False):
            nonlocal written
            page = browser.new_page(
                viewport={"width": width, "height": height},
                device_scale_factor=1,
            )
            page.set_content(html, wait_until="networkidle")
            path.parent.mkdir(parents=True, exist_ok=True)
            if jpeg:
                page.screenshot(path=str(path), type="jpeg", quality=88)
            else:
                page.screenshot(path=str(path), omit_background=transparent)
            page.close()
            written += 1

        for series in SERIES:
            folder = static / "series" / series["slug"]
            shot(cover_html(series, font_css), folder / "cover.jpg", 1080, 1620, jpeg=True)
            for number, title in enumerate(EPISODES[series["slug"]], start=1):
                shot(
                    episode_html(series, number, title, font_css),
                    folder / f"ep-{number:02d}.jpg",
                    540, 960, jpeg=True,
                )
            print(f"  {series['slug']}: cover + {len(EPISODES[series['slug']])} episodes")

        for character in CHARACTERS:
            shot(avatar_html(character, font_css), static / "characters" / f"{character['key']}.png", 512, 512)
        print(f"  {len(CHARACTERS)} character avatars")

        shot(icon_html(font_css, scale=1.45), assets / "icon.png", 512, 512)
        shot(icon_html(font_css, scale=0.27), assets / "favicon.png", 96, 96)
        shot(icon_html(font_css, transparent=True, scale=0.62), assets / "android-icon-foreground.png",
             432, 432, transparent=True)
        shot(icon_bg_html(font_css), assets / "android-icon-background.png", 432, 432)
        shot(icon_html(font_css, transparent=True, mono=True, scale=0.62),
             assets / "android-icon-monochrome.png", 432, 432, transparent=True)
        shot(icon_html(font_css, transparent=True, scale=0.9), assets / "splash-icon.png",
             512, 512, transparent=True)
        shot(feature_html(font_css), store / "feature-graphic.png", 1024, 500)
        print("  app icons, splash, feature graphic")

        browser.close()

    print(f"\n{written} files written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
