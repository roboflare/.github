# roboflare brand generator

Everything in `profile/assets/` is generated from this folder — the mark, the lockups, the raster
exports and the favicon. Nothing is hand-edited; change a parameter here and rebuild.

```bash
python3 brand/build.py             # rebuild every asset
python3 brand/build.py --concepts  # also write the candidate sheets to ../brand-concepts/
python3 brand/build.py --android   # also write the Android launcher foreground
```

`--android` takes the path of the vector drawable to write and defaults to the sibling
`roboparty_android` checkout:

```bash
python3 brand/build.py --android ../roboparty_android/app/src/main/res/drawable/ic_launcher_foreground.xml
```

## Dependencies

| Tool | Used for |
| --- | --- |
| Python 3.9+ | the generator itself |
| `rsvg-convert` (librsvg) | rasterising and measuring the artwork |
| `inkscape` | turning the wordmark text into paths |
| Pillow + NumPy | reading back the rendered alpha channel to measure the artwork |

The typeface is **not** a system dependency: Poppins SemiBold is vendored in
[`fonts/`](fonts) and exposed to Inkscape through a throwaway `XDG_DATA_HOME`, so the build needs
nothing installed.

| File | What it is |
| --- | --- |
| `build.py` | the generator: geometry, colours, exports |
| `svgpath.py` | SVG path parsing and emitting |
| `fonts/Poppins-SemiBold.ttf` | the brand typeface, vendored |
| `fonts/OFL.txt` | the SIL Open Font License 1.1 that covers it |
| `wordmark-paths.svg` | the wordmark as paths, kept as the fallback for fontless builds |

## The parameters that matter

All of these live in the block of constants near the top of `build.py`.

| Constant | Meaning |
| --- | --- |
| `CLAY`, `SLATE`, `IVORY` | the palette |
| `HEX_R`, `HEX_STROKE`, `HEX_ORIENT` | the badge: hexagon circumradius, outline weight (outlined variants only), and whether a vertex points up (`pointy`) or sideways (`flat`) |
| `R_CAP` | cap height of the letter inside the badge, in the nominal 1000 × 1000 space |
| `FONT_FAMILY`, `FONT_WEIGHT`, `FONT_SIZE`, `LETTER_SPACING` | the wordmark's typeface and tracking |
| `CAP_RATIO` | cap height as a share of the em for the typeface — Poppins SemiBold is 0.729 |
| `ALIGN` | `cap` centres the badge on the wordmark's cap-height midline (its foot then dips below the baseline); `baseline` puts the badge's foot on the baseline |
| `MARK_HEIGHT`, `MARK_GAP` | badge size and gap in the lockup, relative to the wordmark's cap height |
| `ANDROID_VIEWPORT`, `ANDROID_HEX_R` | the launcher icon's viewport and badge size, in dp |

## The badge

`badge_art` takes the two colours and the treatment:

| Call | Result |
| --- | --- |
| `badge_art(CLAY, solid=True, knockout=True)` | solid clay hexagon, letter cut out — the primary mark |
| `badge_art(CLAY, IVORY, solid=True)` | solid clay hexagon with the letter drawn in ivory — the dark-surface mark and the launcher icon |
| `badge_art(CLAY, CLAY)` | outlined clay hexagon with a clay letter — a concept-sheet variant only |

The knockout is what lets one asset work on a light page and on a dark one: the hole takes the
colour of the surface behind the mark.


## How the pipeline works

1. The wordmark is written as live text and converted to paths by Inkscape.
2. `svgpath.parse` turns the path data into contours of line, cubic and quadratic segments.
   Poppins is a TrueType font, so Inkscape exports its outlines as quadratics; every command
   Inkscape can emit (`M L H V C S Q T Z`, absolute or relative) is supported and normalised to
   absolute coordinates. Anything else raises, so a toolchain change can never silently produce a
   broken wordmark.
3. **Each glyph stays a separate path.** A glyph's counter is wound against its outline; merging
   the glyphs into one path would fill the counters in.
4. The badge is measured, not guessed at: the artwork is rendered on a staging canvas and its exact
   ink bounds are read back from the alpha channel, then scaled into the inscribed circle of the
   square. That is what makes the mark survive both a square and a circular avatar mask, and what
   lets the lockup align the badge to the wordmark's real ink rather than to its canvas.

The letter inside the hexagon is centred on its **ink**, not on its bounding box. The mass of an R
sits to the left of its box — the stem is heavy and the leg tapers away to the right — so a
box-centred R reads as off-centre inside the hexagon. `svgpath.centroid` flattens the curves and
weights the outline against the counter, which puts the letter's centre of mass on the hexagon's
axis. Vertically the letter keeps its box-centred position: its mass already sits a little high,
which is where it should.

## Adding a variant

Change a constant, run the generator, and look at `../brand-concepts/` — `--concepts` renders two
candidate sheets: the badge on light and dark backgrounds, the badge treatments and the letter
sizes (`badge-sheet.png`), and the same treatments seen in the lockup they will be used in
(`lockup-sheet.png`).
