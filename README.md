# Armor Fitter

Resizes the Trauma Team chest armor STLs to fit a person's body measurements,
keeping the armor's details (rivets, emblem, panel lines, strap slots) the
same shape instead of stretching them. Output pieces are kept within a
Bambu Lab P1P's 256 x 256 x 256 mm build volume.

Status: step 2 of 4 (resize engine, run from the command line). The desktop
app comes in step 3.

- `models/original/` the four original STLs
- `tools/analyze_stl.py` prints the shape numbers the resizer is built on
- `docs/original-analysis.md` what the original armor is and who it fits
- `docs/measurements.md` what each person needs to measure, and how
- `armorfit/` the resize engine (`engine.py` explains how it works)
- `profiles/` one measurement file per person (`example.json` to copy)
- `tests/` checks that details keep their size and the halves still meet

## Setup

```
pip install -r requirements.txt
python tools/analyze_stl.py
```

## Resize for one person

1. Copy `profiles/example.json` to `profiles/<your name>.json` and fill in your
   measurements (`"units"` can be `"in"`, `"cm"` or `"mm"`).
2. Run:

   ```
   python tools/resize.py profiles/<your name>.json
   ```

3. The four resized STLs land in `output/<your name>/`.

Add `--keep-cylinder` to keep the original round curve and only change the
size, instead of shaping the plates to your chest and belly.

## How the resizing works

The plates are laid out flat and every detail (rivets, the emblem, slots,
panel lines, edge bevels) is found from the shape of the mesh. A solver then
stretches only the plain areas between the details, so the plate reaches the
new width and height while the details keep their original size. Finally the
plate is wrapped onto an oval matching your chest or belly measurement, with
the shell's thickness and the details' depth unchanged.

![Original, a smaller person and a bigger person](docs/images/resize-preview.png)

## Tests

```
python -m pytest tests
```
