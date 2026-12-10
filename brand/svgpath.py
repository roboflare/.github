"""Minimal SVG path utilities for the roboflare brand generator.

The brand assets are built with nothing but the Python standard library plus
Inkscape (text -> path) and rsvg-convert (rasterisation), so this module
implements just enough path handling to work with the wordmark:

  * parse the ``d`` attribute of a path into contours of line / curve segments
  * emit the result back as path data

The brand typeface (Poppins) is a TrueType font, so Inkscape exports its
outlines as *quadratic* curves.  Every command Inkscape emits for
``--export-text-to-path`` is therefore supported - M L H V C S Q T Z, absolute
or relative - and everything is normalised to absolute coordinates.  Anything
else raises, so a toolchain change can never silently produce a broken
wordmark.
"""

import re

CMD_RE = re.compile(r"([MmLlHhVvCcSsQqTtZz])")
NUM_RE = re.compile(r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")

LINE = "L"
CUBIC = "C"
QUAD = "Q"


class Contour:
    """One closed subpath: a start point plus a list of segments.

    A line segment is ``[LINE, (x, y)]``, a cubic is
    ``[CUBIC, (x1, y1), (x2, y2), (x3, y3)]`` and a quadratic is
    ``[QUAD, (x1, y1), (x2, y2)]``.  The start point of a segment is always
    the end point of the previous one, which keeps the emitter simple and the
    data compact.
    """

    __slots__ = ("start", "segs")

    def __init__(self, start, segs):
        self.start = (float(start[0]), float(start[1]))
        self.segs = segs

    def nodes(self):
        """Every vertex of the contour, start first, end of the last segment last."""
        pts = [self.start]
        for s in self.segs:
            pts.append(s[-1])
        return pts

    def signed_area(self):
        pts = self.nodes()
        a = 0.0
        for i in range(len(pts)):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % len(pts)]
            a += x0 * y1 - x1 * y0
        return a / 2.0


def _tokenize(d):
    toks = []
    for part in CMD_RE.split(d):
        part = part.strip()
        if not part:
            continue
        if CMD_RE.fullmatch(part):
            toks.append(("c", part))
        else:
            for value in NUM_RE.findall(part):
                toks.append(("n", float(value)))
    return toks


def parse(d):
    """Parse path data into a list of :class:`Contour`."""
    toks = _tokenize(d)
    contours = []
    cur = None
    x = y = 0.0
    # the last control point, needed by the smooth variants (S and T)
    last_cubic_ctrl = None
    last_quad_ctrl = None
    cmd = None
    i = 0
    while i < len(toks):
        kind, val = toks[i]
        if kind == "c":
            cmd = val
            i += 1
            if cmd in "Zz":
                if cur is not None and cur.segs:
                    contours.append(cur)
                    # closing a subpath returns the current point to its start
                    x, y = cur.start
                cur = None
                last_cubic_ctrl = last_quad_ctrl = None
                continue
        args = []
        while i < len(toks) and toks[i][0] == "n":
            args.append(toks[i][1])
            i += 1
        rel = cmd.islower()
        c = cmd.upper()
        if c == "M":
            if not args:
                continue
            nx, ny = (x + args[0], y + args[1]) if rel else (args[0], args[1])
            if cur is not None and cur.segs:
                contours.append(cur)
            cur = Contour((nx, ny), [])
            x, y = nx, ny
            cmd = "l" if rel else "L"      # extra pairs after a moveto are linetos
            args = args[2:]
            last_cubic_ctrl = last_quad_ctrl = None
        elif c == "L":
            for k in range(0, len(args) - 1, 2):
                nx, ny = (x + args[k], y + args[k + 1]) if rel else (args[k], args[k + 1])
                cur.segs.append([LINE, (nx, ny)])
                x, y = nx, ny
                last_cubic_ctrl = last_quad_ctrl = None
        elif c == "H":
            for a in args:
                nx = x + a if rel else a
                cur.segs.append([LINE, (nx, y)])
                x = nx
                last_cubic_ctrl = last_quad_ctrl = None
        elif c == "V":
            for a in args:
                ny = y + a if rel else a
                cur.segs.append([LINE, (x, ny)])
                y = ny
                last_cubic_ctrl = last_quad_ctrl = None
        elif c == "C":
            for k in range(0, len(args) - 5, 6):
                if rel:
                    p1 = (x + args[k], y + args[k + 1])
                    p2 = (x + args[k + 2], y + args[k + 3])
                    p3 = (x + args[k + 4], y + args[k + 5])
                else:
                    p1 = (args[k], args[k + 1])
                    p2 = (args[k + 2], args[k + 3])
                    p3 = (args[k + 4], args[k + 5])
                cur.segs.append([CUBIC, p1, p2, p3])
                x, y = p3
                last_cubic_ctrl = p2
                last_quad_ctrl = None
        elif c == "S":
            for k in range(0, len(args) - 3, 4):
                if rel:
                    p2 = (x + args[k], y + args[k + 1])
                    p3 = (x + args[k + 2], y + args[k + 3])
                else:
                    p2 = (args[k], args[k + 1])
                    p3 = (args[k + 2], args[k + 3])
                if last_cubic_ctrl is None:
                    p1 = (x, y)
                else:
                    p1 = (2 * x - last_cubic_ctrl[0], 2 * y - last_cubic_ctrl[1])
                cur.segs.append([CUBIC, p1, p2, p3])
                x, y = p3
                last_cubic_ctrl = p2
                last_quad_ctrl = None
        elif c == "Q":
            for k in range(0, len(args) - 3, 4):
                if rel:
                    p1 = (x + args[k], y + args[k + 1])
                    p2 = (x + args[k + 2], y + args[k + 3])
                else:
                    p1 = (args[k], args[k + 1])
                    p2 = (args[k + 2], args[k + 3])
                cur.segs.append([QUAD, p1, p2])
                x, y = p2
                last_quad_ctrl = p1
                last_cubic_ctrl = None
        elif c == "T":
            for k in range(0, len(args) - 1, 2):
                p2 = (x + args[k], y + args[k + 1]) if rel else (args[k], args[k + 1])
                if last_quad_ctrl is None:
                    p1 = (x, y)
                else:
                    p1 = (2 * x - last_quad_ctrl[0], 2 * y - last_quad_ctrl[1])
                cur.segs.append([QUAD, p1, p2])
                x, y = p2
                last_quad_ctrl = p1
                last_cubic_ctrl = None
        else:
            raise ValueError("unsupported path command %r" % cmd)
    if cur is not None and cur.segs:
        contours.append(cur)
    return contours


def emit(contours, precision=3):
    """Emit contours as a single path, in absolute coordinates."""
    def fmt(v):
        return f"{v:.{precision}f}"

    out = []
    for c in contours:
        out.append(f"M {fmt(c.start[0])} {fmt(c.start[1])}")
        for s in c.segs:
            if s[0] == LINE:
                out.append(f"L {fmt(s[1][0])} {fmt(s[1][1])}")
            elif s[0] == CUBIC:
                out.append("C " + " ".join(fmt(v) for p in s[1:] for v in p))
            else:
                out.append("Q " + " ".join(fmt(v) for p in s[1:] for v in p))
        out.append("Z")
    return " ".join(out)


def flatten(contour, steps=16):
    """The contour as a polygon; curves are subdivided into line segments."""
    pts = [contour.start]
    for s in contour.segs:
        if s[0] == LINE:
            pts.append(s[1])
        elif s[0] == QUAD:
            p0 = pts[-1]
            p1, p2 = s[1], s[2]
            for i in range(1, steps + 1):
                t = i / steps
                u = 1.0 - t
                pts.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                            u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
        else:
            p0 = pts[-1]
            p1, p2, p3 = s[1], s[2], s[3]
            for i in range(1, steps + 1):
                t = i / steps
                u = 1.0 - t
                pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0]
                            + 3 * u * t * t * p2[0] + t**3 * p3[0],
                            u**3 * p0[1] + 3 * u * u * t * p1[1]
                            + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return pts


def centroid(contours, steps=16):
    """The area-weighted centre of the ink.

    A glyph's counters are wound against its outline, so they subtract from
    it: the result is the centre of the ink that is actually painted, not of
    the outline.  This is what makes a letter optically centred - the mass of
    an R sits to the left of its bounding box, and a box-centred R reads as
    off-centre inside a container.
    """
    area = cx = cy = 0.0
    for c in contours:
        pts = flatten(c, steps)
        a = px = py = 0.0
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            cross = x0 * y1 - x1 * y0
            a += cross
            px += (x0 + x1) * cross
            py += (y0 + y1) * cross
        area += a / 2.0
        cx += px / 6.0
        cy += py / 6.0
    if abs(area) < 1e-9:
        return (0.0, 0.0)
    return (cx / area, cy / area)
