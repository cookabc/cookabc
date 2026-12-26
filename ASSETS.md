# Profile artwork

`README.md` and `README.zh-CN.md` are the published GitHub profile. Every image
they show lives under `assets/proof-20261222/`, in four editions: desktop and
phone, light and dark.

## Rebuilding

```bash
npm install && npx playwright install chromium   # once
node tools/capture.mjs                            # live sites → .capture/
python3 -m venv .venv && .venv/bin/pip install -r tools/requirements.txt
npm run render                                   # .capture/ → assets/proof-20261222/
```

`capture.mjs` checks HTTP status, screen-specific controls, fonts and visible
images before promoting all four screenshots together. If capture fails the
previous set stays in place. After an interrupted rename, inspect
`.capture.previous/` before retrying. Run `npm run test:capture` to exercise
the capture workflow with local fixtures, including a failed fourth request.

`render.py` builds in a temporary folder and checks both profiles against it
before replacing the proof folder. A failed install restores the previous
folder. After an interrupted rename, inspect the hidden `.proof-*.previous`
backup under `assets/` before running again.

## Source material

- `*-proof-*.svg`: typeset sheets. Every word on them comes from the public
  products. Kachi uses the rally / selloff concept and trick from
  `content/packs/t1-finance-news/en-US/course.json`, plus pairs and counts from
  all eight packs. Kachi 交易街 uses the `route` stops in
  `games/kachi-investor/game/i18n/zh-CN.json`, the ticket/risk rules in
  `KACHI.md` and `ga-kernel.js`.
- `*-screens-*.png`: unretouched captures, made by `tools/capture.mjs` at
  1440 px (desktop) and 390 px (phone). Kachi comes from kachi-duo.vercel.app
  and Kachi 交易街 from kachi-game.vercel.app; `KACHI_URL` and `KACHI_GAME_URL`
  override the two. They are scaled and framed, never redrawn.
- `masthead-*.svg`: the name sheet, with the profile's only animation.

## Rules

- Two inks: plate A (blue) and plate B (red), plus their overprint. Only the
  captured screens bring in any other colour.
- Type is converted to outlines at build time, so the SVGs do not depend on
  fonts installed on the viewer's machine.
- Numbers, dates and states in the screens are a snapshot of capture day, not
  live data.
- Real links stay in the Markdown; none are drawn into an image.

## Checking

Run `python3 tools/check_assets.py` and `python3 -m unittest discover -s tests -v`.
The checker validates both README editions, local image references, alt text,
explicit anchors, matching bilingual destinations, ordered desktop and phone variants, PNG dimensions and chunk checksums, and SVG
animation timelines. It also rejects executable SVG content.

## Font licences

None of these fonts is covered by this repository's MIT licence. All are under
the SIL Open Font License 1.1.

- `assets/ark-pixel-12px-proportional-latin.woff2`: Ark Pixel by TakWolf. Full
  text in `assets/ArkPixel-OFL.txt`.
- `tools/fonts/archivo-latin.woff2`: Archivo by the Archivo Project Authors
  (Omnibus-Type).
- `tools/fonts/bricolage-grotesque-latin.woff2`: Bricolage Grotesque by the
  Bricolage Grotesque Project Authors.

The build only reads these fonts to draw outlines; no font file ships inside
the artwork.
