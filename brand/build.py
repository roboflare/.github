#!/usr/bin/env python3
"""roboflare brand builder.

The roboflare identity is built from scratch here - it does not reuse
RoboParty's visual identity (no disc, no robot head, no eye slots, no
antenna, and none of its colours).

THE MARK
--------
A hexagonal badge: a solid regular hexagon with the letter R standing inside
it, cut out of the hexagon.

  * BADGE   the hexagon is solid clay.  The letter is knocked out of it, so
            the hole takes the colour of the surface behind the mark: the
            same asset reads as an ivory R on a light page and as a dark R
            on a dark one.  The dark-surface variant draws the letter in
            ivory instead, so the letter never reads as a void.
  * R       the letter is set in the brand typeface, Poppins SemiBold.  It is
            left alone: no cuts, no chamfers, nothing clever.  The identity is
            carried by the type and the colour, not by ornament.

THE WORDMARK
------------
"ROBOFLARE" is set in the same typeface, in capitals with open tracking, and
converted to paths - so the wordmark renders identically everywhere and needs
no font installed.  It is a single colour: the brand lives in one clay tone,
and a near-black half next to it does not sit with it.

Palette
-------
  clay  #D97757   the brand: the badge and the whole wordmark
  slate #141413   the dark ground
  ivory #FAF9F5   the paper: the letter on a dark surface

The artwork is measured and auto-fitted into the inscribed circle of the
square, so it survives both a square and a circular avatar mask.

Usage
-----
  python3 brand/build.py             # rebuild every asset
  python3 brand/build.py --concepts  # also write the candidate sheets
  python3 brand/build.py --android   # also write the Android launcher icon
"""

import math
import os
import re
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import svgpath  # noqa: E402

REPO = os.path.dirname(HERE)
ASSETS = os.path.join(REPO, "profile", "assets")
OUT = os.path.join(HERE, "out")
CONCEPTS = os.path.join(os.path.dirname(REPO), "brand-concepts")
FONTS = os.path.join(HERE, "fonts")

# ------------------------------------------------------------------ palette
SLATE = "#141413"        # the ink - the dark ground
CLAY = "#D97757"         # the brand colour: the badge and the whole wordmark
IVORY = "#FAF9F5"        # the paper - the letter on a dark surface

# ------------------------------------------------------------------- canvas
CANVAS = 1000
SAFE_R = 432             # content must stay within this radius of the centre
STAGE = 1600             # working canvas used for measuring

# -------------------------------------------------------------------- badge
HEX_R = 392              # hexagon circumradius in nominal space
HEX_STROKE = 42          # weight of the hexagon outline (outlined variants only)
HEX_ORIENT = "pointy"    # "pointy" | "flat"
R_CAP = 420              # cap height of the R inside the badge

# ----------------------------------------------------------------- wordmark
FONT_FAMILY = "Poppins"
FONT_WEIGHT = 600
FONT_SIZE = 126
CAP_RATIO = 0.729        # cap height / em for Poppins SemiBold
LETTER_SPACING = 12
BASELINE = 320
ALIGN = "cap"            # "cap" | "baseline" - how the mark meets the wordmark
MARK_HEIGHT = 1.58       # mark height relative to the wordmark's cap height
MARK_GAP = 0.44          # gap between mark and wordmark, relative to the cap

# ------------------------------------------------------------------ android
ANDROID_VIEWPORT = 108   # dp - the adaptive-icon viewport
ANDROID_HEX_R = 29.0     # dp - circumradius of the hexagon centreline
ANDROID_BG = SLATE       # the launcher background
ANDROID_HEX = CLAY       # the hexagon outline
ANDROID_LETTER = IVORY   # the letter
ANDROID_TARGET = os.path.join(
    os.path.dirname(REPO), "roboparty_android", "app", "src", "main", "res",
    "drawable", "ic_launcher_foreground.xml")

# Inkscape is slow; the wordmark is converted to paths once per run.
_GLYPH_CACHE = {}


def poly(pts):
    return " ".join(
        ("M" if i == 0 else "L") + f"{x:.1f} {y:.1f}" for i, (x, y) in enumerate(pts)
    ) + " Z"


def hexagon_points(cx, cy, r, orient="pointy"):
    """The vertices of a regular hexagon; ``pointy`` puts a vertex at the top."""
    if orient == "pointy":
        angles = [90 + 60 * k for k in range(6)]
    else:
        angles = [0 + 60 * k for k in range(6)]
    return [(cx + r * math.cos(math.radians(a)), cy - r * math.sin(math.radians(a)))
            for a in angles]


def hexagon_path(cx, cy, r, orient="pointy"):
    """Regular hexagon as a path; ``pointy`` puts a vertex at the top."""
    return poly(hexagon_points(cx, cy, r, orient))


def transform(contours, scale, tx, ty):
    """Apply a similarity transform to a list of contours."""
    out = []
    for c in contours:
        segs = []
        for s in c.segs:
            if s[0] == svgpath.LINE:
                segs.append([svgpath.LINE,
                             (s[1][0] * scale + tx, s[1][1] * scale + ty)])
            else:
                segs.append([s[0]] + [
                    (p[0] * scale + tx, p[1] * scale + ty) for p in s[1:]])
        out.append(svgpath.Contour(
            (c.start[0] * scale + tx, c.start[1] * scale + ty), segs))
    return out


def bbox(contours):
    pts = [p for c in contours for p in c.nodes()]
    return (min(p[0] for p in pts), min(p[1] for p in pts),
            max(p[0] for p in pts), max(p[1] for p in pts))


# =================================================================== glyphs ==
def inkscape_env():
    """Environment that makes Inkscape see the vendored brand typeface.

    The fonts live in the repository and are exposed through a throwaway
    XDG_DATA_HOME, so nothing is installed on the build machine.
    """
    env = dict(os.environ)
    if os.path.isdir(FONTS):
        xdg = os.path.join(OUT, "_xdg")
        target = os.path.join(xdg, "fonts")
        os.makedirs(target, exist_ok=True)
        for name in os.listdir(FONTS):
            if name.lower().endswith((".ttf", ".otf")):
                shutil.copy(os.path.join(FONTS, name), os.path.join(target, name))
        env["XDG_DATA_HOME"] = xdg
    return env


def font_available():
    return os.path.isdir(FONTS) and any(
        n.lower().endswith((".ttf", ".otf")) for n in os.listdir(FONTS))


def inkscape_available():
    return shutil.which("inkscape") is not None


def live_text_available():
    """Can the wordmark be converted from live text on this machine?

    Both the typeface and Inkscape are needed.  Inkscape alone is not enough:
    without the vendored font it would silently substitute another typeface
    and the wordmark would quietly change shape.
    """
    return font_available() and inkscape_available()


def _fallback_glyphs(text, font_size):
    """Glyph outlines from the committed wordmark, for machines without a font.

    ``wordmark-paths.svg`` holds the nine letters of ROBOFLARE, each as its
    own path, laid out at the wordmark's own size.  The badge's letter is the
    wordmark's R, scaled up from it.
    """
    path = os.path.join(HERE, "wordmark-paths.svg")
    if not os.path.exists(path):
        raise RuntimeError(
            f"no brand typeface and no committed wordmark at {path}")
    with open(path, encoding="utf-8") as f:
        svg = f.read()
    datas = re.findall(r"<path[^>]*?\bd=\"([^\"]+)\"", svg)
    contours = [svgpath.parse(d) for d in datas]
    if text == "ROBOFLARE":
        glyphs = contours
    elif len(text) == 1 and text in "ROBOFLARE":
        glyphs = [contours["ROBOFLARE".index(text)]]
    else:
        raise RuntimeError(f"no committed outlines for {text!r}")
    k = font_size / float(FONT_SIZE)
    if abs(k - 1.0) > 1e-9:
        glyphs = [transform(g, k, 0.0, 0.0) for g in glyphs]
    return glyphs


def text_to_glyphs(text, font_size=FONT_SIZE, letter_spacing=LETTER_SPACING,
                   baseline=BASELINE):
    """Return one list of contours per character, via Inkscape text-to-path."""
    key = (text, font_size, letter_spacing, baseline)
    if key in _GLYPH_CACHE:
        return _GLYPH_CACHE[key]
    if live_text_available():
        glyphs = _live_text_to_glyphs(text, font_size, letter_spacing, baseline)
    else:
        glyphs = _fallback_glyphs(text, font_size)
    _GLYPH_CACHE[key] = glyphs
    return glyphs


def _live_text_to_glyphs(text, font_size, letter_spacing, baseline):
    os.makedirs(OUT, exist_ok=True)
    src = os.path.join(OUT, "_text.svg")
    dst = os.path.join(OUT, "_text_path.svg")
    with open(src, "w", encoding="utf-8") as f:
        f.write(
            '<svg xmlns="http://www.w3.org/2000/svg" width="2400" height="700" '
            'viewBox="-200 -200 2400 700">'
            f'<text x="0" y="{baseline}" font-family="{FONT_FAMILY}" '
            f'font-weight="{FONT_WEIGHT}" font-size="{font_size}" '
            f'letter-spacing="{letter_spacing}" fill="#000">{text}</text></svg>'
        )
    subprocess.run(
        ["inkscape", src, "--export-type=svg", "--export-plain-svg",
         "--export-text-to-path", f"--export-filename={dst}"],
        check=True, capture_output=True, env=inkscape_env(),
    )
    with open(dst, encoding="utf-8") as f:
        svg = f.read()
    paths = re.findall(r"<path[^>]*?\bd=\"([^\"]+)\"", svg)
    if len(paths) != len(text):
        raise RuntimeError(f"expected {len(text)} glyph paths, got {len(paths)}")
    glyphs = [svgpath.parse(d) for d in paths]
    for f in (src, dst):
        os.remove(f)
    return glyphs


# ==================================================================== marks ==
def badge_contours(orient=None, size=1000, r_cap=None):
    """The badge geometry: the hexagon and the letter.

    Both come back as contours in the nominal 1000 x 1000 space, so the
    artwork can be emitted as SVG or re-projected (the Android launcher icon
    does exactly that).
    """
    orient = orient or HEX_ORIENT
    r_cap = R_CAP if r_cap is None else r_cap
    cx = cy = CANVAS / 2.0

    pts = hexagon_points(cx, cy, HEX_R, orient)
    hex_contours = [svgpath.Contour(
        pts[0], [[svgpath.LINE, p] for p in pts[1:]] + [[svgpath.LINE, pts[0]]])]

    glyph = text_to_glyphs("R", font_size=size)[0]
    scale = r_cap / (size * CAP_RATIO)
    x0, y0, x1, y1 = bbox(glyph)
    # Centre the letter on its ink, not on its bounding box.  The mass of an
    # R sits to the left of its box - the stem is heavy and the leg tapers
    # away to the right - so a box-centred R reads as off-centre inside the
    # hexagon.  Vertically the letter keeps its box-centred position: its
    # mass already sits a little high, which is where it should.
    gx, _gy = svgpath.centroid(glyph)
    glyph = transform(glyph, scale, cx - gx * scale,
                      cy - (y0 + y1) / 2.0 * scale)
    return hex_contours, glyph


def badge_art(hex_colour, letter_colour=None, solid=False, knockout=False,
              orient=None, size=1000, r_cap=None):
    """The badge mark, drawn in the nominal 1000x1000 space.

    solid=True      the hexagon is filled solid rather than stroked
    knockout=True   the letter is cut out of the hexagon instead of being
                    drawn - the hole takes the colour of whatever is behind
                    the mark, which is what makes one asset work on a light
                    and on a dark surface
    letter_colour   what the letter is drawn in when it is not knocked out
    """
    hex_contours, glyph = badge_contours(orient, size, r_cap)
    hex_d = svgpath.emit(hex_contours)
    r_d = svgpath.emit(glyph)

    if solid:
        # the hexagon is filled and the letter is cut out of it; the letter's
        # own counter keeps the fill, because even-odd fills it twice
        body = f'<path d="{hex_d} {r_d}" fill="{hex_colour}" fill-rule="evenodd"/>'
        if not knockout:
            body += (f'<path d="{r_d}" fill="{letter_colour}" '
                     f'fill-rule="evenodd"/>')
        return body

    return (f'<path d="{hex_d}" fill="none" stroke="{hex_colour}" '
            f'stroke-width="{HEX_STROKE}" stroke-linejoin="miter"/>'
            f'<path d="{r_d}" fill="{letter_colour}" fill-rule="evenodd"/>')


# ================================================================ measuring ==
def measure(body, view=None):
    """Render on a staging canvas; return the content bbox and its extent.

    The result is in canvas units (the nominal 1000x1000 space), not staging
    pixels: the staging render is only a measuring device.
    """
    os.makedirs(OUT, exist_ok=True)
    view = view or f"0 0 {CANVAS} {CANVAS}"
    src = os.path.join(OUT, "_stage.svg")
    png = os.path.join(OUT, "_stage.png")
    with open(src, "w", encoding="utf-8") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{STAGE}" '
                f'height="{STAGE}" viewBox="{view}">{body}</svg>')
    subprocess.run(["rsvg-convert", "-w", str(STAGE), "-h", str(STAGE), src,
                    "-o", png], check=True)
    im = Image.open(png).convert("RGBA")
    alpha = im.getchannel("A")
    box = alpha.getbbox()
    if box is None:
        raise RuntimeError("nothing rendered")
    # staging pixels -> canvas units
    k = CANVAS / float(STAGE)
    x0, y0, x1, y1 = box[0] * k, box[1] * k, box[2] * k, box[3] * k
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    ys, xs = np.nonzero(np.asarray(alpha) > 8)
    r = float(np.hypot(xs * k - cx, ys * k - cy).max())
    for f in (src, png):
        os.remove(f)
    return (x0, y0, x1, y1), cx, cy, r


def fit_transform(body):
    """Scale + translate the artwork so it sits centred inside the safe circle.

    Also returns the artwork's true bounding box in canvas space, which is
    what the lockup has to align to - the artwork does not fill the canvas.
    """
    (x0, y0, x1, y1), cx, cy, r = measure(body)
    scale = min(SAFE_R / r, CANVAS * 0.94 / (2 * r))
    tx = CANVAS / 2.0 - cx * scale
    ty = CANVAS / 2.0 - cy * scale
    box = (x0 * scale + tx, y0 * scale + ty, x1 * scale + tx, y1 * scale + ty)
    return scale, tx, ty, box


def svg(body, w=CANVAS, h=CANVAS, view=None):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        'viewBox="{view}">{body}</svg>\n'
    ).format(w=w, h=h, view=view or f"0 0 {w} {h}", body=body)


def render(src, size, out, height=None):
    subprocess.run(
        ["rsvg-convert", "-w", str(size), "-h", str(height or size), src, "-o", out],
        check=True,
    )


# =================================================================== lockup ==
def wordmark_paths(colour, word="ROBOFLARE"):
    """The wordmark as path data, one entry per letter.

    The wordmark is a single colour - the brand lives in one clay tone, and a
    near-black half next to it does not sit with it.

    The letters must stay in separate paths: a glyph's counter is wound
    against its outline, and merging glyphs into one path would fill the
    counters in.
    """
    glyphs = text_to_glyphs(word)
    return [(svgpath.emit(glyph), colour) for glyph in glyphs]


def build_lockup(mark_body, box, paths):
    """Horizontal lockup: the badge plus the wordmark.

    ALIGN "baseline": the mark's visual bottom sits on the wordmark's baseline.
    ALIGN "cap":      the mark is centred on the wordmark's cap-height
                      midline, so its foot dips slightly below the baseline.

    The mark is positioned from its true ink bounds, not from the 1000px
    canvas - the artwork does not fill its canvas after auto-fitting, so
    canvas-based placement leaves the mark floating high.
    """
    font_size = FONT_SIZE
    cap = font_size * CAP_RATIO
    baseline = BASELINE
    mark_h = cap * MARK_HEIGHT
    gap = cap * MARK_GAP

    content_h = box[3] - box[1]
    L = mark_h / content_h
    ax = -L * box[0]
    if ALIGN == "baseline":
        ay = baseline - L * box[3]
    else:
        cap_centre = baseline - cap / 2.0
        content_centre = (box[1] + box[3]) / 2.0
        ay = cap_centre - L * content_centre

    mark = f'<g transform="translate({ax:.3f} {ay:.3f}) scale({L:.5f})">{mark_body}</g>'
    word_x = L * (box[2] - box[0]) + gap
    word = "".join(
        f'<path d="{d}" fill="{colour}" fill-rule="evenodd"/>' for d, colour in paths)
    word = f'<g transform="translate({word_x:.2f} 0)">{word}</g>'
    return mark + "\n" + word


def fit_viewbox(body, pad=12):
    """Measure the drawn lockup and return a tight viewBox around it."""
    os.makedirs(OUT, exist_ok=True)
    src = os.path.join(OUT, "_lock.svg")
    png = os.path.join(OUT, "_lock.png")
    with open(src, "w", encoding="utf-8") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="2400" '
                f'height="700" viewBox="-200 -200 2400 700">{body}</svg>')
    subprocess.run(["rsvg-convert", "-w", "2400", "-h", "700", src, "-o", png],
                   check=True)
    im = Image.open(png).convert("RGBA")
    bb = im.getbbox()
    for f in (src, png):
        os.remove(f)
    x0, y0, x1, y1 = bb[0] - 200, bb[1] - 200, bb[2] - 200, bb[3] - 200
    return (x0 - pad, y0 - pad, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad)


# =================================================================== assets ==
def write_mark(name, art):
    """Fit a mark into the safe circle and write the SVG."""
    scale, tx, ty, box = fit_transform(art)
    body = f'<g transform="translate({tx:.2f} {ty:.2f}) scale({scale:.5f})">{art}</g>'
    path = os.path.join(ASSETS, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg(body))
    return path, body, box


def lockup_body(art, word_colour):
    """The lockup as SVG body plus its tight viewBox."""
    scale, tx, ty, box = fit_transform(art)
    mark_body = (f'<g transform="translate({tx:.2f} {ty:.2f}) '
                 f'scale({scale:.5f})">{art}</g>')
    paths = wordmark_paths(word_colour)
    body = build_lockup(mark_body, box, paths)
    return body, fit_viewbox(body)


def write_lockup(name, art, word_colour):
    """Fit the badge and set the wordmark next to it; write the SVG."""
    body, vb = lockup_body(art, word_colour)
    w, h = vb[2], vb[3]
    path = os.path.join(ASSETS, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" '
            'viewBox="{vx:.2f} {vy:.2f} {w:.2f} {h:.2f}">{body}</svg>\n'.format(
                w=w, h=h, vx=vb[0], vy=vb[1], body=body))
    return path, w, h


def write_android_foreground(path):
    """The Android adaptive-icon foreground: the badge on the brand ground.

    An adaptive icon is a 108dp viewport of which only the middle 72dp
    survives every launcher mask, so the badge is sized to sit well inside
    the 66dp safe circle.  The hexagon is solid clay and the letter is drawn
    in ivory on top of it, because the launcher background is dark.
    """
    cx = cy = ANDROID_VIEWPORT / 2.0
    k = ANDROID_HEX_R / HEX_R          # the nominal 1000-space -> dp
    ox = cx - CANVAS / 2.0 * k
    oy = cy - CANVAS / 2.0 * k
    hex_contours, glyph = badge_contours()
    hex_d = svgpath.emit(transform(hex_contours, k, ox, oy), precision=2)
    r_d = svgpath.emit(transform(glyph, k, ox, oy), precision=2)
    xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<vector xmlns:android="http://schemas.android.com/apk/res/android"\n'
        '    android:width="108dp"\n'
        '    android:height="108dp"\n'
        '    android:viewportWidth="108"\n'
        '    android:viewportHeight="108">\n'
        '    <path\n'
        f'        android:pathData="{hex_d}"\n'
        f'        android:fillColor="#FF{ANDROID_HEX.lstrip("#")}" />\n'
        '    <path\n'
        f'        android:fillColor="#FF{ANDROID_LETTER.lstrip("#")}"\n'
        '        android:fillType="evenodd"\n'
        f'        android:pathData="{r_d}" />\n'
        '</vector>\n')
    with open(path, "w", encoding="utf-8") as f:
        f.write(xml)
    return path


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(ASSETS, exist_ok=True)
    if "--concepts" in sys.argv:
        write_concepts()
        return

    if "--android" in sys.argv:
        i = sys.argv.index("--android")
        target = sys.argv[i + 1] if i + 1 < len(sys.argv) else ANDROID_TARGET
        if not target.endswith(".xml"):
            raise SystemExit("--android takes the path of the vector drawable")
        write_android_foreground(target)
        print("wrote", target)

    # --- the badge -------------------------------------------------------
    # The hexagon is solid clay and the letter is cut out of it, so the hole
    # takes the colour of the surface behind the mark: one asset works on a
    # light page and on a dark one.  The dark-surface variant draws the
    # letter in ivory instead, so the letter never reads as a void.
    art = badge_art(CLAY, solid=True, knockout=True)
    art_dark = badge_art(CLAY, IVORY, solid=True)

    for name, artwork in (("roboflare-mark.svg", art),
                          ("roboflare-mark-on-dark.svg", art_dark)):
        path, _, _ = write_mark(name, artwork)
        print("wrote", path)

    # --- the lockups -----------------------------------------------------
    path, w, h = write_lockup("roboflare-lockup.svg", art, CLAY)
    print("wrote", path)
    path, dw, dh = write_lockup("roboflare-lockup-on-dark.svg", art_dark, CLAY)
    print("wrote", path)

    # --- raster ----------------------------------------------------------
    mark = os.path.join(ASSETS, "roboflare-mark.svg")
    for size in (1024, 512, 256):
        render(mark, size, os.path.join(ASSETS, f"roboflare-mark-{size}.png"))
    for size in (64, 48, 32, 16):
        render(mark, size, os.path.join(OUT, f"roboflare-mark-{size}.png"))
    ico = Image.open(os.path.join(OUT, "roboflare-mark-32.png")).convert("RGBA")
    ico.save(os.path.join(ASSETS, "favicon.ico"), format="ICO",
             sizes=[(32, 32), (16, 16)])
    render(os.path.join(ASSETS, "roboflare-lockup.svg"), int(w),
           os.path.join(ASSETS, "roboflare-lockup.png"), height=int(h))
    print("wrote raster assets")

    # --- the wordmark as a fallback for machines without the font ---------
    fallback = os.path.join(HERE, "wordmark-paths.svg")
    with open(fallback, "w", encoding="utf-8") as f:
        f.write(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<svg xmlns="http://www.w3.org/2000/svg" width="0" height="0" '
            'viewBox="0 0 0 0">\n'
            + "".join(f'<path d="{d}" fill="{c}"/>\n'
                      for d, c in wordmark_paths(CLAY))
            + '</svg>\n')
    print("wrote", fallback)


# ================================================================= concepts ==
def _cell(art, x, y, size):
    """Place a fitted mark into a cell of the concept sheet."""
    scale, tx, ty, box = fit_transform(art)
    body = f'<g transform="translate({tx:.2f} {ty:.2f}) scale({scale:.5f})">{art}</g>'
    s = size / CANVAS
    return (f'<g transform="translate({x:.2f} {y:.2f}) scale({s:.5f})">'
            f'{body}</g>')


def _label(text, x, y, size=17, colour="#6b6960", anchor="middle"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="DejaVu Sans, sans-serif" '
            f'font-size="{size}" fill="{colour}" text-anchor="{anchor}">{text}</text>')


def write_concepts():
    """Candidate sheet: badge treatment, hexagon orientation, letter size."""
    os.makedirs(CONCEPTS, exist_ok=True)
    width, height = 1800, 1400
    parts = [f'<rect width="{width}" height="{height}" fill="#FAF9F5"/>']

    variants = [
        ("solid clay, letter knocked out",
         lambda: badge_art(CLAY, solid=True, knockout=True)),
        ("solid clay, letter in ivory",
         lambda: badge_art(CLAY, IVORY, solid=True)),
        ("outlined clay, letter in clay",
         lambda: badge_art(CLAY, CLAY)),
        ("solid slate, letter knocked out",
         lambda: badge_art(SLATE, solid=True, knockout=True)),
        ("flat hexagon",
         lambda: badge_art(CLAY, solid=True, knockout=True, orient="flat")),
    ]
    cell = 250
    step = 320
    for row, bg in enumerate(("#FAF9F5", "#141413")):
        top = 60 + row * 370
        parts.append(f'<rect x="0" y="{top - 34}" width="{width}" height="330" fill="{bg}"/>')
        parts.append(_label("on a dark background" if row else "on a light background",
                             40, top - 44, 20, "#87867F" if row else "#6b6960",
                             anchor="start"))
        for i, (name, make) in enumerate(variants):
            art = make()
            x = 130 + i * step
            parts.append(_cell(art, x, top, cell))
            parts.append(_label(name, x + cell / 2, top + cell + 30,
                                 colour="#87867F" if row else "#6b6960"))

    # the size of the letter inside the badge
    top = 830
    parts.append(_label("size of the letter inside the badge", 40, top - 44, 20,
                        anchor="start"))
    for i, cap in enumerate((360, 420, 480)):
        art = badge_art(CLAY, solid=True, knockout=True, r_cap=cap)
        x = 220 + i * 320
        parts.append(_cell(art, x, top, cell))
        parts.append(_label(f"cap {cap}", x + cell / 2, top + cell + 30))

    path = os.path.join(CONCEPTS, "badge-sheet.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
                f'height="{height}" viewBox="0 0 {width} {height}">{"".join(parts)}</svg>')
    render(path, width, os.path.join(CONCEPTS, "badge-sheet.png"), height=height)
    print("wrote", path)

    write_lockup_concepts()


def write_lockup_concepts():
    """The leading badge treatments, seen in the lockup they will be used in."""
    os.makedirs(CONCEPTS, exist_ok=True)
    variants = [
        ("solid clay, letter knocked out",
         lambda: badge_art(CLAY, solid=True, knockout=True)),
        ("solid clay, letter in ivory",
         lambda: badge_art(CLAY, IVORY, solid=True)),
        ("outlined clay, letter in clay",
         lambda: badge_art(CLAY, CLAY)),
        ("solid slate, letter knocked out",
         lambda: badge_art(SLATE, solid=True, knockout=True)),
    ]
    width = 1300
    row_h = 150
    height = 40 + 2 * (len(variants) * row_h + 40)
    parts = []
    for row, bg in enumerate(("#FAF9F5", "#141413")):
        block_top = 40 + row * (len(variants) * row_h + 40)
        parts.append(f'<rect x="0" y="{block_top}" width="{width}" '
                     f'height="{len(variants) * row_h}" fill="{bg}"/>')
        for i, (name, make) in enumerate(variants):
            art = make()
            body, vb = lockup_body(art, CLAY)
            k = 940.0 / vb[2]
            y = block_top + i * row_h + (row_h - vb[3] * k) / 2.0
            parts.append(
                f'<g transform="translate(40 {y:.2f}) scale({k:.5f}) '
                f'translate({-vb[0]:.2f} {-vb[1]:.2f})">{body}</g>')
            parts.append(_label(name, width - 30, block_top + i * row_h + row_h / 2 + 5,
                                 17, "#87867F" if row else "#6b6960", anchor="end"))
    path = os.path.join(CONCEPTS, "lockup-sheet.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
                f'height="{height}" viewBox="0 0 {width} {height}">{"".join(parts)}</svg>')
    render(path, width, os.path.join(CONCEPTS, "lockup-sheet.png"), height=height)
    print("wrote", path)


if __name__ == "__main__":
    main()
