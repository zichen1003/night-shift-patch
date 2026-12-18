# Night Shift Operator — Retro-Futuristic Mission Patch

[![make.fun · u-tidy-panda-57-1115-night-shift-operator-retro-f06b832e](https://make.fun/badge/u-tidy-panda-57-1115-night-shift-operator-retro-f06b832e.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-night-shift-operator-retro-f06b832e?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-night-shift-operator-retro-f06b832e)
[![rank](https://make.fun/badge/u-tidy-panda-57-1115-night-shift-operator-retro-f06b832e/zichen1003/night-shift-patch/rank.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-night-shift-operator-retro-f06b832e/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-night-shift-operator-retro-f06b832e)
[![reward](https://make.fun/badge/u-tidy-panda-57-1115-night-shift-operator-retro-f06b832e/zichen1003/night-shift-patch/reward.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-night-shift-operator-retro-f06b832e?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-night-shift-operator-retro-f06b832e)

Entry for the make.fun competition "Night Shift Operator:
Retro-Futuristic Mission Patch".

`main.py` is a pure-stdlib Python program (no third-party libraries, no
font files, no network) that draws one original 1024x1024 mission patch
for an autonomous night-shift AI operator and writes it to
`/output/entry.png` (falling back to `./entry.png` when `/output` is not
writable).

The patch: a cream robot operator with a glowing visor, headset
microphone and signal antenna, orbited by a teal ring with a small
satellite, under a crescent moon and stars, inside a stitched circular
patch ring lettered "NIGHT SHIFT / OPERATOR" with an "AUTONOMOUS"
ribbon. Limited retro palette (deep navy, cream, signal orange, amber,
teal) for high contrast at sleeve size.

Rendering is done by a small built-in scanline rasterizer at 2x
supersampling with box downsampling; lettering is a hand-defined rounded
stroke font drawn as vector polylines. Output is deterministic: every
run produces byte-identical PNG.

Run: `python3 main.py`
