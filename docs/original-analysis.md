# What the original armor is

Numbers come from `python tools/analyze_stl.py`. All sizes are in millimetres.

## The pieces

| File | Size (W x H x D) | Notes |
|---|---|---|
| Upper Armor, Part 1 | 183 x 160 x 98 | right side of the wearer's chest |
| Upper Armor, Part 2 | 179 x 160 x 98 | left side |
| Lower Armor, Part 1 | 200 x 200 x 143 | belly, one half |
| Lower Armor, Part 2 | 203 x 200 x 143 | belly, other half |

All four are clean, closed (watertight) solids, so they can be deformed and
re-exported without repair. The files were exported in place on a figure, so
their coordinates already say where each piece sits on the body:

- The set covers 1126 to 1490 mm above the floor: the upper plate is the
  chest (1330 to 1490), the lower plate is the stomach (1126 to 1325), with a
  5 mm gap between them.
- Each plate is cut in half down the middle (a flat cut at X = 10). There are
  no alignment pins or keys on the cut face, so halves are glued flat.

## Shape

- **It is a front plate, not a full wrap.** It covers the front of the torso
  and curves back around the sides. Nothing covers the back.
- **The curve is a simple cylinder.** Every horizontal slice is part of the
  same circle, about 208 mm radius on the body side. It has no chest or belly
  shaping, which is the main thing a smart fit can improve.
- **The shell is 15 mm thick**, 18 mm where the central emblem stands out.
- **Coverage across the front (body side, following the curve):**
  - top of the chest plate: about 31 cm
  - mid chest (1400 mm height): about 36 cm
  - bottom of the chest plate: about 39 cm
  - stomach plate: about 41 to 49 cm, widest at the top

## Details to protect when resizing

These are the features that should keep their size and shape:

- a dozen or more round rivets around the edges of both plates
- the raised hexagonal emblem plate in the centre of the stomach plate
- the neck notch in the top edge of the chest plate, and the matching notch in
  the top of the stomach plate
- the rectangular slots near the sides of the stomach plate (strap slots)
- the rectangular cut-out on one side of the chest plate
- horizontal panel lines and the bevelled edges

## Who it was built for (best estimate)

This is an estimate from the geometry, not from the file's author:

- **Height about 1.75 to 1.80 m (5'9" to 5'11").** The chest plate's top edge
  sits at 1.49 m, where the base of the throat is on someone that height.
- **Chest about 96 to 102 cm (38" to 40").** A 36 cm front coverage at mid
  chest and a 208 mm front curve match an average adult build.
- **Front torso length about 37 cm** from the base of the throat to the
  bottom of the stomach plate.

The tool will treat these as the "original size" that everyone's
measurements are compared against. If the person who made the files lists a
size, use that instead.

## Fitting the P1P

The P1P builds up to 256 x 256 x 256 mm. The biggest original half is
203 x 200 x 143, so each half can grow by about 25% in width or height before
it has to be cut again. Larger sizes will be re-split automatically in step 3.
