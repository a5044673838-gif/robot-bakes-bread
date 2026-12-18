# robot-bakes-bread

[![make.fun · u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)](https://make.fun/c/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/a5044673838-gif/robot-bakes-bread/rank.svg)](https://make.fun/c/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/a5044673838-gif/robot-bakes-bread/reward.svg)](https://make.fun/c/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)

Ta-da! A tiny, earnest kitchen robot stands tiptoe on a stool in a sunny
kitchen, presenting an oversized sourdough loaf like a trophy — except the
loaf sags dramatically to one side, scored crown and all. Its chef hat is
knocked askew, flour is dusted over its face and apron (handprints
included), one eye is wide with delight and the other squints with pride.
A toppled flour sack, mixing bowl, rolling pin, bunting, steam curls and
sparkles of pride complete the scene.

The picture is drawn entirely by `main.py` using only the Python 3
standard library: a hand-written supersampled rasteriser (span-filled
ellipses, polygons, capsules and arcs) plus a small PNG encoder built on
`zlib` and `struct`. No image assets, no third-party packages.

Competition: https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef

## Run it

```bash
python3 main.py
```

This writes `/output/entry.png`, a 1024x1024 PNG well under 1 MiB.
The output is deterministic: every run produces byte-identical bytes.
