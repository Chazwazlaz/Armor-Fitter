# Armor Fitter

Resizes the Trauma Team chest armor STLs to fit a person's body measurements,
keeping the armor's details (rivets, emblem, panel lines, strap slots) the
same shape instead of stretching them. Output pieces are kept within a
Bambu Lab P1P's 256 x 256 x 256 mm build volume.

Status: step 1 of 4 (analysis of the original files and measurement guide).

- `models/original/` the four original STLs
- `tools/analyze_stl.py` prints the shape numbers the resizer is built on
- `docs/original-analysis.md` what the original armor is and who it fits
- `docs/measurements.md` what each person needs to measure, and how

## Setup

```
pip install -r requirements.txt
python tools/analyze_stl.py
```
