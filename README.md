# roboflare brand assets

Official logo and wordmark assets for the [roboflare](https://github.com/roboflare) organization.

The organization profile README lives in [`profile/README.md`](profile/README.md) and renders the
mark and wordmark from `profile/assets/`.

## Assets

| File | Use |
| --- | --- |
| [`profile/assets/roboflare-mark.svg`](profile/assets/roboflare-mark.svg) | Primary vector mark — favicons, avatars, inline on light and dark backgrounds |
| [`profile/assets/roboflare-lockup-outlined.svg`](profile/assets/roboflare-lockup-outlined.svg) | Wordmark lockup with the lettering converted to paths (renders identically everywhere) |
| [`profile/assets/roboflare-mark-1024.png`](profile/assets/roboflare-mark-1024.png) | Raster mark, 1024 × 1024 — use for the organization avatar upload |
| [`profile/assets/roboflare-mark-512.png`](profile/assets/roboflare-mark-512.png) | Raster mark, 512 × 512 |
| [`profile/assets/roboflare-mark-256.png`](profile/assets/roboflare-mark-256.png) | Raster mark, 256 × 256 |
| [`profile/assets/roboflare-lockup.png`](profile/assets/roboflare-lockup.png) | Raster wordmark lockup, 911 × 155 |
| [`profile/assets/favicon.ico`](profile/assets/favicon.ico) | Multi-resolution favicon |

## Usage

```markdown
<img src="https://raw.githubusercontent.com/roboflare/.github/main/profile/assets/roboflare-mark.svg" width="120" alt="roboflare">
```

Reference images from a README with the relative path `assets/roboflare-mark.svg` — GitHub
resolves these to `https://github.com/roboflare/.github/raw/main/profile/assets/…`.

### Clear space and minimum size

Keep a clear space of at least **0.25 × the mark's cap height** on every side. The mark stays
legible down to **16 px**; below that, use the 1024 PNG rather than scaling the SVG.

### Colors

| Role | Hex |
| --- | --- |
| Violet (letterform) | `#7C3AED` |
| Orange (counter flare) | `#FF7A1A` |

The mark has a transparent background and reads on both light and dark surfaces.

## Notes

- The lettering in `roboflare-lockup-outlined.svg` is outlined, not live text, so it needs no
  font installation and cannot shift between renders.
- Do not recolor, rotate, shear, or stretch the mark. The orange counter flare stays upright and
  symmetric — angularity comes from the chamfered letterform corners, not from a tilted star.

## License

See [LICENSE](LICENSE).
