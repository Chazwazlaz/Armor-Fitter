"""Body measurement profiles.

A profile is a small JSON file, one per person, for example:

    {
      "name": "Chase",
      "units": "in",
      "height": 70,
      "chest_around": 40,
      "front_chest_width": 15,
      "belly_around": 36,
      "front_belly_width": 18,
      "front_torso_length": 15,
      "clearance_mm": 5
    }

All lengths are converted to millimetres on load. See docs/measurements.md for
how to take each measurement.
"""

import json
from dataclasses import asdict, dataclass

UNIT_TO_MM = {"mm": 1.0, "cm": 10.0, "in": 25.4}

LENGTH_FIELDS = (
    "height",
    "chest_around",
    "front_chest_width",
    "belly_around",
    "front_belly_width",
    "front_torso_length",
)


@dataclass
class Profile:
    """One person's measurements, in millimetres."""

    name: str
    height: float
    chest_around: float
    front_chest_width: float
    belly_around: float
    front_belly_width: float
    front_torso_length: float
    clearance_mm: float = 5.0

    @classmethod
    def from_dict(cls, data):
        units = data.get("units", "mm")
        if units not in UNIT_TO_MM:
            raise ValueError(f"units must be one of {sorted(UNIT_TO_MM)}, got {units!r}")
        scale = UNIT_TO_MM[units]
        missing = [f for f in LENGTH_FIELDS if f not in data]
        if missing:
            raise ValueError(f"profile is missing: {', '.join(missing)}")
        values = {f: float(data[f]) * scale for f in LENGTH_FIELDS}
        for f, v in values.items():
            if v <= 0:
                raise ValueError(f"{f} must be positive")
        return cls(
            name=data.get("name", "unnamed"),
            clearance_mm=float(data.get("clearance_mm", 5.0)),
            **values,
        )

    @classmethod
    def load(cls, path):
        # utf-8-sig also accepts files that Windows saved with a byte-order mark
        with open(path, encoding="utf-8-sig") as f:
            return cls.from_dict(json.load(f))

    def to_dict(self):
        d = asdict(self)
        d["units"] = "mm"
        return d

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)


# Best estimate of the body the original files were built for
# (docs/original-analysis.md). The front widths are the plate's own coverage,
# so a person with these numbers gets the original width back.
ORIGINAL = Profile(
    name="original",
    height=1780.0,
    chest_around=990.0,
    front_chest_width=356.0,
    belly_around=900.0,
    front_belly_width=450.0,
    front_torso_length=364.0,
    clearance_mm=5.0,
)
