"""Armor Fitter desktop app.

Run from the project folder:

    python app.py

Pick or create a person's profile on the left, type their measurements, then
press Preview to see the resized armor next to the original, or Export STLs
to write the print files to output/<name>/.
"""

import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk

import matplotlib

matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

from .engine import load_original, resize  # noqa: E402
from .pins import PIN_FITS, PIN_SIZES, PinOptions, export_for_print, fits_bed  # noqa: E402
from .profile import LENGTH_FIELDS, UNIT_TO_MM, Profile  # noqa: E402

if getattr(sys, "frozen", False):
    # Running as "Armor Fitter.exe": the bundled files are unpacked in
    # sys._MEIPASS, and people's profiles and exports go next to the .exe.
    BUNDLE = sys._MEIPASS
    ROOT = os.path.dirname(sys.executable)
else:
    BUNDLE = ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROFILES = os.path.join(ROOT, "profiles")
ORIGINALS = os.path.join(BUNDLE, "models", "original")
OUTPUT = os.path.join(ROOT, "output")

LABELS = {
    "height": "Height",
    "chest_around": "Chest around",
    "front_chest_width": "Front chest width",
    "belly_around": "Belly around",
    "front_belly_width": "Front belly width",
    "front_torso_length": "Front torso length",
}

HELP = {
    "height": "Standing straight, no shoes.",
    "chest_around": "All the way around at the fullest point, under the armpits.",
    "front_chest_width": "Front only, armpit crease to armpit crease, following the chest.",
    "belly_around": "All the way around at the belly button.",
    "front_belly_width": "Front only at the belly button, side seam to side seam.",
    "front_torso_length": "Dip at the base of the throat down to where the armor should stop.",
}


def fits_p1p(mesh):
    """True if the part fits the P1P bed."""
    return fits_bed(mesh)


def list_profiles():
    if not os.path.isdir(PROFILES):
        return []
    return sorted(f[:-5] for f in os.listdir(PROFILES) if f.endswith(".json"))


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Armor Fitter")
        self.geometry("1150x740")
        self.minsize(900, 560)
        self.parts = None
        self.busy = False

        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self._build_form()
        self._build_preview()
        self._refresh_profiles()

    # ---------------------------------------------------------------- layout

    def _build_form(self):
        form = ttk.Frame(self, padding=12)
        form.grid(row=0, column=0, sticky="ns")

        ttk.Label(form, text="Person", font=("", 11, "bold")).grid(row=0, column=0, sticky="w")
        self.profile_var = tk.StringVar()
        self.profile_box = ttk.Combobox(form, textvariable=self.profile_var, width=22)
        self.profile_box.grid(row=1, column=0, columnspan=2, sticky="we", pady=(2, 0))
        self.profile_box.bind("<<ComboboxSelected>>", lambda e: self.load_profile())
        ttk.Label(form, text="Pick a saved person, or type a new name.",
                  foreground="gray").grid(row=2, column=0, columnspan=3, sticky="w")

        ttk.Label(form, text="Units").grid(row=3, column=0, sticky="w", pady=(10, 0))
        self.units_var = tk.StringVar(value="in")
        units = ttk.Frame(form)
        units.grid(row=3, column=1, columnspan=2, sticky="w", pady=(10, 0))
        for u in ("in", "cm", "mm"):
            ttk.Radiobutton(units, text=u, value=u, variable=self.units_var,
                            command=self._convert_units).pack(side="left")
        self._last_units = "in"

        self.vars = {}
        row = 4
        for field in LENGTH_FIELDS:
            ttk.Label(form, text=LABELS[field]).grid(row=row, column=0, sticky="w", pady=(8, 0))
            var = tk.StringVar()
            ttk.Entry(form, textvariable=var, width=10).grid(row=row, column=1, sticky="w", pady=(8, 0))
            ttk.Label(form, text=HELP[field], foreground="gray", wraplength=260,
                      font=("", 8)).grid(row=row + 1, column=0, columnspan=3, sticky="w")
            self.vars[field] = var
            row += 2

        ttk.Label(form, text="Clearance (mm)").grid(row=row, column=0, sticky="w", pady=(8, 0))
        self.clear_var = tk.StringVar(value="5")
        ttk.Entry(form, textvariable=self.clear_var, width=10).grid(row=row, column=1, sticky="w", pady=(8, 0))
        row += 1

        self.cyl_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(form, text="Keep the original round curve",
                        variable=self.cyl_var).grid(row=row, column=0, columnspan=3, sticky="w", pady=(10, 0))
        row += 1
        self.pins_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(form, text="Add alignment pins and split for the P1P",
                        variable=self.pins_var).grid(row=row, column=0, columnspan=3, sticky="w")
        row += 1

        pin_row = ttk.Frame(form)
        pin_row.grid(row=row, column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Label(pin_row, text="Pin size").pack(side="left")
        self.pin_size_var = tk.StringVar(value="5 mm")
        ttk.Combobox(pin_row, textvariable=self.pin_size_var, state="readonly", width=6,
                     values=[f"{d:g} mm" for d in PIN_SIZES]).pack(side="left", padx=(4, 10))
        ttk.Label(pin_row, text="Fit").pack(side="left")
        self.pin_fit_var = tk.StringVar(value="glue")
        ttk.Combobox(pin_row, textvariable=self.pin_fit_var, state="readonly", width=9,
                     values=list(PIN_FITS)).pack(side="left", padx=(4, 0))
        row += 1
        self.grooves_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(form, text="Glue grooves and bevelled ends on pins",
                        variable=self.grooves_var).grid(row=row, column=0, columnspan=3, sticky="w")
        row += 1
        ttk.Label(form, foreground="gray", font=("", 8), wraplength=290,
                  text="Fit: snug = tight press fit, standard = slides in, "
                       "glue = room for glue all round (easiest to assemble).").grid(
            row=row, column=0, columnspan=3, sticky="w")
        row += 1

        buttons = ttk.Frame(form)
        buttons.grid(row=row, column=0, columnspan=3, sticky="we", pady=(14, 0))
        ttk.Button(buttons, text="Save person", command=self.save_profile).pack(side="left")
        self.preview_btn = ttk.Button(buttons, text="Preview", command=self.preview)
        self.preview_btn.pack(side="left", padx=6)
        self.export_btn = ttk.Button(buttons, text="Export STLs", command=self.export)
        self.export_btn.pack(side="left")
        row += 1
        ttk.Button(form, text="Open STL file...", command=self.open_stl).grid(
            row=row, column=0, columnspan=3, sticky="w", pady=(6, 0))
        row += 1


    def _build_preview(self):
        frame = ttk.Frame(self, padding=(0, 12, 12, 12))
        frame.grid(row=0, column=1, sticky="nsew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        self.fig = Figure(figsize=(8, 6), dpi=90)
        self.canvas = FigureCanvasTkAgg(self.fig, master=frame)
        self.canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")
        self.status = tk.StringVar(value="Ready.")
        ttk.Label(frame, textvariable=self.status, justify="left").grid(
            row=1, column=0, sticky="w", pady=(8, 0))
        self.fig.text(0.5, 0.5, "Press Preview to see the armor", ha="center", color="gray")
        self.canvas.draw()

    # -------------------------------------------------------------- profiles

    def _refresh_profiles(self):
        names = list_profiles()
        self.profile_box["values"] = names
        if names and not self.profile_var.get():
            self.profile_var.set("example" if "example" in names else names[0])
            self.load_profile()

    def _convert_units(self):
        new = self.units_var.get()
        old = self._last_units
        if new == old:
            return
        factor = UNIT_TO_MM[old] / UNIT_TO_MM[new]
        for var in self.vars.values():
            try:
                var.set(f"{float(var.get()) * factor:.1f}")
            except ValueError:
                pass
        self._last_units = new

    def load_profile(self):
        import json
        name = self.profile_var.get().strip()
        path = os.path.join(PROFILES, name + ".json")
        if not os.path.exists(path):
            return
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
        units = data.get("units", "mm")
        self.units_var.set(units)
        self._last_units = units
        for field, var in self.vars.items():
            var.set(str(data.get(field, "")))
        self.clear_var.set(str(data.get("clearance_mm", 5)))
        self.status.set(f"Loaded {name}.")

    def _form_data(self):
        name = self.profile_var.get().strip()
        if not name:
            raise ValueError("Type a name for this person first.")
        data = {"name": name, "units": self.units_var.get()}
        for field, var in self.vars.items():
            text = var.get().strip()
            if not text:
                raise ValueError(f"{LABELS[field]} is empty.")
            try:
                data[field] = float(text)
            except ValueError:
                raise ValueError(f"{LABELS[field]} must be a number.") from None
        try:
            data["clearance_mm"] = float(self.clear_var.get())
        except ValueError:
            raise ValueError("Clearance must be a number.") from None
        Profile.from_dict(data)          # validates
        return data

    def save_profile(self):
        import json
        try:
            data = self._form_data()
        except ValueError as e:
            messagebox.showerror("Armor Fitter", str(e))
            return None
        os.makedirs(PROFILES, exist_ok=True)
        path = os.path.join(PROFILES, data["name"] + ".json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        self._refresh_profiles()
        self.status.set(f"Saved {os.path.relpath(path, ROOT)}.")
        return data

    # ---------------------------------------------------------------- resize

    def _run(self, work, done, message):
        if self.busy:
            return
        try:
            data = self._form_data()
        except ValueError as e:
            messagebox.showerror("Armor Fitter", str(e))
            return
        self.busy = True
        self.preview_btn.state(["disabled"])
        self.export_btn.state(["disabled"])
        self.status.set(message)
        profile = Profile.from_dict(data)
        keep = self.cyl_var.get()

        def job():
            try:
                if self.parts is None:
                    self.parts = load_original(ORIGINALS)
                result = work(profile, keep)
                self.after(0, lambda: done(profile, result))
            except Exception as e:  # show any failure instead of dying silently
                err = e
                self.after(0, lambda: self._failed(err))
            finally:
                self.after(0, self._idle)

        threading.Thread(target=job, daemon=True).start()

    def _idle(self):
        self.busy = False
        self.preview_btn.state(["!disabled"])
        self.export_btn.state(["!disabled"])

    def _failed(self, err):
        self.status.set("Something went wrong.")
        messagebox.showerror("Armor Fitter", f"{type(err).__name__}: {err}")

    def preview(self):
        self._run(lambda p, k: resize(self.parts, p, keep_cylinder=k, max_edge=15.0),
                  self._show_preview, "Building preview...")

    def _show_preview(self, profile, meshes):
        self.draw_meshes([("Original", self.parts), (profile.name, meshes)])
        self.status.set(self._size_report(meshes))

    def draw_meshes(self, views):
        """Draw one 3D view per (title, {name: mesh}) pair, all at the same scale."""
        import numpy as np
        self.fig.clear()
        bounds = np.array([m.bounds for _, ms in views for m in ms.values()])
        lo, hi = bounds[:, 0].min(0) - 10, bounds[:, 1].max(0) + 10
        # matplotlib's z is up, so plot (x, z, y)
        lo, hi = lo[[0, 2, 1]], hi[[0, 2, 1]]
        for i, (title, ms) in enumerate(views):
            ax = self.fig.add_subplot(1, len(views), i + 1, projection="3d")
            for m in ms.values():
                v = m.vertices
                ax.plot_trisurf(v[:, 0], v[:, 2], v[:, 1], triangles=m.faces,
                                color="#b8bcc2", edgecolor="none", shade=True, linewidth=0)
            ax.view_init(12, -70)
            ax.set_xlim(lo[0], hi[0])
            ax.set_ylim(lo[1], hi[1])
            ax.set_zlim(lo[2], hi[2])
            ax.set_box_aspect(hi - lo, zoom=1.25)
            ax.set_axis_off()
            ax.set_title(title)
        self.fig.text(0.5, 0.02, "Drag to rotate, right-drag to zoom", ha="center",
                      color="gray", fontsize=8)
        self.fig.subplots_adjust(left=0, right=1, bottom=0.05, top=0.95, wspace=0)
        self.canvas.draw()

    def open_stl(self):
        """Preview any STL file, for example one already exported."""
        from tkinter import filedialog
        import trimesh
        paths = filedialog.askopenfilenames(
            title="Open STL", initialdir=OUTPUT if os.path.isdir(OUTPUT) else ROOT,
            filetypes=[("STL files", "*.stl"), ("All files", "*.*")])
        if not paths:
            return
        meshes = {}
        for p in paths:
            m = trimesh.load(p)
            if len(m.faces) > 60000:      # keep the preview quick if possible
                try:
                    m = m.simplify_quadric_decimation(face_count=60000)
                except Exception:
                    pass
            meshes[os.path.basename(p)] = m
        self.draw_meshes([(", ".join(meshes)[:60], meshes)])
        self.status.set(self._size_report(meshes))

    def export(self):
        add_pins = self.pins_var.get()
        opts = self.pin_options()

        def work(p, k):
            meshes = resize(self.parts, p, keep_cylinder=k)
            return export_for_print(meshes, os.path.join(OUTPUT, p.name), pins=add_pins, opts=opts)
        self._run(work, self._exported, "Exporting STLs (a few seconds)...")

    def pin_options(self):
        return PinOptions(diameter=float(self.pin_size_var.get().split()[0]),
                          fit=self.pin_fit_var.get(),
                          glue_grooves=self.grooves_var.get())

    def _exported(self, profile, meshes):
        folder = os.path.join(OUTPUT, profile.name)
        self.status.set(f"Saved to output/{profile.name}/\n\n" + self._size_report(meshes))
        if messagebox.askyesno("Armor Fitter",
                               f"Saved {len(meshes)} STLs to\n{folder}\n\nOpen the folder?"):
            open_folder(folder)

    @staticmethod
    def _size_report(meshes):
        lines = []
        for name, m in meshes.items():
            w, h, d = m.extents
            ok = "" if fits_p1p(m) else "  TOO BIG for P1P"
            lines.append(f"{name[:-4]}: {w:.0f} x {h:.0f} x {d:.0f} mm{ok}")
        return "\n".join(lines)


def open_folder(path):
    if sys.platform.startswith("win"):
        os.startfile(path)  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.run(["open", path], check=False)
    else:
        subprocess.run(["xdg-open", path], check=False)


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
