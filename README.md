# Armor Fitter

Resizes the Trauma Team chest armor STLs to fit a person's body measurements,
keeping the armor's details (rivets, emblem, panel lines, strap slots) the
same shape instead of stretching them. Output pieces are kept within a
Bambu Lab P1P's 256 x 256 x 256 mm build volume.

Status: step 3 done (resize engine, desktop app, alignment pins, P1P splitting).
Step 4 (cheap fit-check prints) is next.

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

## Quick start for friends (Windows, no Python needed)

Download `Armor-Fitter-Windows.zip` from the latest release, unzip it, and
double-click **Armor Fitter.exe**. Profiles and exported STLs are saved in
the `profiles` and `output` folders next to the .exe. (Windows may warn that
the app is from an unknown publisher; click **More info > Run anyway**.)

To build the .exe yourself: double-click `build_exe.bat`. The zip lands in
`dist\`.

## Quick start from source (Windows)

1. Install Python 3.11 or newer from https://www.python.org/downloads/ and
   tick **Add python.exe to PATH** in the installer.
2. Download this project (the release ZIP, or **Code > Download ZIP**) and
   unzip it.
3. Double-click **Setup (run once).bat**.
4. Double-click **Run Armor Fitter.bat**, type your name and measurements
   (see `docs/measurements.md`), press **Preview**, then **Export STLs**.
5. Your print files are in `output\<your name>\`. Open them in Bambu Studio.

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
4. **Export STLs** writes the print files to `output/<name>/` and offers to
   open the folder. With **Add alignment pins** ticked (the default), every
   seam gets matching pin holes, any part too big for the P1P is cut in
   two with holes across the new cut too, and a `Pins (N).stl` file holds
   the 5 mm pins to print and glue in.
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

Add `--no-pins` to skip pin holes and splitting. Add `--keep-cylinder` to keep the original round curve and only change the
size, instead of shaping the plates to your chest and belly.

## How the resizing works

The plates are laid out flat and every detail (rivets, the emblem, slots,
panel lines, edge bevels) is found from the shape of the mesh. A solver then
stretches only the plain areas between the details, so the plate reaches the
new width and height while the details keep their original size. Finally the
plate is wrapped onto an oval matching your chest or belly measurement, with
the shell's thickness and the details' depth unchanged.

![Original, a smaller person and a bigger person](docs/images/resize-preview.png)

## Alignment pins

- Pins are 15 mm long and 4, 5 (default) or 6 mm across. Holes go 8.5 mm
  deep into each side.
- **Fit** sets how loose the holes are: `snug` (+0.1 mm, press fit),
  `standard` (+0.15 mm, slides in) or `glue` (+0.25 mm, the default: room for
  a layer of glue all round, so pins push in easily and the halves can still
  be lined up before the glue sets).
- **Glue grooves** (on by default) put a small groove along each pin so
  trapped air and extra glue can escape, and bevel the ends so the pin finds
  the hole without scraping the glue off.
- From the command line: `--pin-size 4|5|6`, `--pin-fit snug|standard|glue`,
  `--no-glue-grooves`.
- They're placed along the middle of the seam face, about every 45 mm, with
  at least 1.5 mm of plastic around each hole.
- Pins print lying down on a small flat, so the layer lines run along the
  pin and it won't snap at the seam.
- Parts that don't fit the 256 mm P1P bed are cut across their longest side
  (named `...a.stl` and `...b.stl`) and get pins across that cut as well.

![Pin holes on the seam faces](docs/images/seam-pins.png)

![Plain pin and glue-groove pin](docs/images/pins.png)

## Tests

```
python -m pytest tests
```
