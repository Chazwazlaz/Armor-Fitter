# Armor Fitter

Resizes the Trauma Team chest armor STLs to fit a person's body measurements,
keeping the armor's details (rivets, emblem, panel lines, strap slots) the
same shape instead of stretching them. Output pieces are kept within a
Bambu Lab P1P's 256 x 256 x 256 mm build volume.

Status: step 3 in progress. The resize engine and a simple desktop app work;
alignment pins and re-splitting for the P1P come next.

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

## The app

```
python app.py
```

1. Pick a person from the list, or type a new name.
2. Choose inches, cm or mm and type the six measurements (hints under each
   box say how to take them). **Save person** stores them in `profiles/`.
3. **Preview** shows the original armor next to the resized one. Drag to
   rotate, right-drag to zoom. Each part's size is listed under the buttons,
   with a warning if it's too big for the P1P.
4. **Export STLs** writes the four print files to `output/<name>/` and offers
   to open the folder.
5. **Open STL file...** previews any STL, for example ones you exported earlier.

![The app](docs/images/app.png)

## Resize from the command line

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
