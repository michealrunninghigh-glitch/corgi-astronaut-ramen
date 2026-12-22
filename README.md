# Corgi Astronaut Slurping Ramen in Zero Gravity

[![make.fun competition](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8.svg)](https://make.fun/c/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)
[![rank](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/michealrunninghigh-glitch/corgi-astronaut-ramen/rank.svg)](https://make.fun/c/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)
[![reward](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/michealrunninghigh-glitch/corgi-astronaut-ramen/reward.svg)](https://make.fun/c/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)

An original procedural illustration for the
[make.fun competition](https://make.fun/c/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8):
a cheerful corgi in a tiny astronaut suit floats beside a porthole
overlooking Earth, slurping instant ramen with chopsticks while an
escaped noodle loops into a heart in zero gravity.

## How it works

`main.py` is pure Python standard library (no PIL, no assets). It
rasterises layered shapes — ellipses, polygons, capsules and cubic
Bezier strokes with alpha blending — on a 2048x2048 canvas, box
downsamples to 1024x1024 for anti-aliasing, and writes a PNG with
`zlib`/`struct` to `/output/entry.png`. The render is fully
deterministic: two runs produce byte-identical output.

## Run

```sh
python3 -P -s main.py   # writes /output/entry.png (1024x1024)
```

## License

MIT — see [LICENSE](LICENSE).
