"""
Fractal Tree GUI with enhancements (Day 52 upgraded)
Features:
 - Wind animation (branches sway)
 - Falling leaves
 - Seasons mode (spring, summer, autumn, winter)
 - Save output automatically as PNG (button)
 - UI sliders for angle, shrink factor, thickness, depth

Requires: Pillow (for saving PNG)
    pip install pillow
Run:
    python fractal_tree_gui.py
"""
import tkinter as tk
from tkinter import ttk
import math
import random
import time
from PIL import Image, ImageGrab, ImageOps
import io
import os
import sys

# ---------- Configuration ----------
CANVAS_W = 1000
CANVAS_H = 700
BG = "#0b0f1a"

# Seasons palettes (branch_color, leaf_colors list)
SEASONS = {
    "Spring": {"bg": "#0b1724", "branch": (80, 50, 30), "leaves": ["#a6e22e", "#8fd14b", "#d3ff9a"]},
    "Summer": {"bg": "#061826", "branch": (60, 40, 28), "leaves": ["#2ecc71", "#27ae60", "#7bd389"]},
    "Autumn": {"bg": "#1b0f0a", "branch": (90, 50, 20), "leaves": ["#f39c12", "#e74c3c", "#d35400", "#c0392b"]},
    "Winter": {"bg": "#041525", "branch": (120, 120, 120), "leaves": ["#cfe6ff", "#ffffff"]},
}

# ---------- Utility functions ----------
def rgb_to_hex(rgb):
    return "#%02x%02x%02x" % rgb

def lerp(a,b,t):
    return a + (b-a)*t

# ---------- Main App ----------
class FractalApp:
    def __init__(self, root):
        self.root = root
        root.title("Fractal Tree — Enhanced")
        self.canvas = tk.Canvas(root, width=CANVAS_W, height=CANVAS_H, bg=BG)
        self.canvas.grid(row=0, column=0, rowspan=20, sticky="nsew")

        # Controls frame
        ctrl = ttk.Frame(root, padding=8)
        ctrl.grid(row=0, column=1, sticky="nw")

        row = 0
        ttk.Label(ctrl, text="Angle (deg)").grid(row=row, column=0, sticky="w")
        row+=1
        self.angle_var = tk.DoubleVar(value=25.0)
        self.angle_slider = ttk.Scale(ctrl, from_=5, to=45, variable=self.angle_var, command=self._on_param)
        self.angle_slider.grid(row=row, column=0, sticky="ew")
        row+=1

        ttk.Label(ctrl, text="Shrink (0.5-0.9)").grid(row=row, column=0, sticky="w")
        row+=1
        self.shrink_var = tk.DoubleVar(value=0.72)
        self.shrink_slider = ttk.Scale(ctrl, from_=0.5, to=0.9, variable=self.shrink_var, command=self._on_param)
        self.shrink_slider.grid(row=row, column=0, sticky="ew")
        row+=1

        ttk.Label(ctrl, text="Thickness (start)").grid(row=row, column=0, sticky="w")
        row+=1
        self.thick_var = tk.IntVar(value=10)
        self.thick_slider = ttk.Scale(ctrl, from_=1, to=18, variable=self.thick_var, command=self._on_param)
        self.thick_slider.grid(row=row, column=0, sticky="ew")
        row+=1

        ttk.Label(ctrl, text="Depth (recursion)").grid(row=row, column=0, sticky="w")
        row+=1
        self.depth_var = tk.IntVar(value=9)
        self.depth_slider = ttk.Scale(ctrl, from_=4, to=13, variable=self.depth_var, command=self._on_param)
        self.depth_slider.grid(row=row, column=0, sticky="ew")
        row+=1

        # Season
        ttk.Label(ctrl, text="Season").grid(row=row, column=0, sticky="w")
        row+=1
        self.season_var = tk.StringVar(value="Summer")
        season_menu = ttk.OptionMenu(ctrl, self.season_var, "Summer", *SEASONS.keys(), command=lambda *_: self.redraw())
        season_menu.grid(row=row, column=0, sticky="ew")
        row+=1

        # Wind & leaves
        self.wind_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(ctrl, text="Wind (sway)", variable=self.wind_var).grid(row=row, column=0, sticky="w")
        row+=1
        self.leaves_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(ctrl, text="Falling leaves", variable=self.leaves_var).grid(row=row, column=0, sticky="w")
        row+=1

        # Buttons
        ttk.Button(ctrl, text="Redraw", command=self.redraw).grid(row=row, column=0, sticky="ew", pady=(8,2))
        row+=1
        ttk.Button(ctrl, text="Save PNG", command=self.save_png).grid(row=row, column=0, sticky="ew")
        row+=1
        ttk.Button(ctrl, text="Clear Leaves", command=self._clear_leaves).grid(row=row, column=0, sticky="ew", pady=(6,0))
        row+=1

        # Info label
        self.info_label = ttk.Label(ctrl, text="Press Save PNG to capture canvas", wraplength=220)
        self.info_label.grid(row=row, column=0, sticky="w", pady=(8,0))
        row+=1

        # canvas state
        self.wind_phase = 0.0
        self.leaves = []  # list of dicts: {x,y,vy,age,color,radius}
        self.running = True

        # layout weight
        root.rowconfigure(0, weight=1)
        root.columnconfigure(0, weight=1)

        # Start animation loop
        self.redraw()
        self._animate()

    def _on_param(self, *args):
        # immediate redraw on slider change
        self.redraw()

    def _clear_leaves(self):
        self.leaves.clear()
        self.redraw()

    def redraw(self):
        # draw fractal tree once (not clearing leaves) — leaves re-rendered in animate
        self.canvas.delete("all")
        season = SEASONS.get(self.season_var.get(), SEASONS["Summer"])
        self.canvas.config(bg=season["bg"])
        # draw ground
        ground_y = CANVAS_H - 30
        self.canvas.create_rectangle(0, ground_y, CANVAS_W, CANVAS_H, fill="#081610", outline="")

        # compute params
        angle = math.radians(self.angle_var.get())
        shrink = self.shrink_var.get()
        thickness = int(self.thick_var.get())
        depth = int(self.depth_var.get())

        # start point
        x0, y0 = CANVAS_W//2, CANVAS_H - 60
        # Draw recursively
        self._draw_branch(x0, y0, -math.pi/2, depth, length=120, thickness=thickness, angle=angle, shrink=shrink, season=season)

    def _draw_branch(self, x, y, heading, depth, length, thickness, angle, shrink, season):
        """
        Draw a branch from (x,y) in direction `heading` (radians).
        """
        if depth <= 0 or length < 4:
            return

        # sway due to wind: small angle offset based on heading and wind phase
        wind_amp = 0.0
        if self.wind_var.get():
            wind_amp = math.sin(self.wind_phase + length * 0.01) * (0.18 * (1.0 / (depth+1)))

        # endpoint
        h = heading + wind_amp
        x2 = x + math.cos(h) * length
        y2 = y + math.sin(h) * length

        # branch color gradient: from trunk to twig
        t = depth / max(1, int(self.depth_var.get()))
        branch_rgb = season["branch"]
        # make twig lighter for low depth
        twig_rgb = tuple(int(lerp(branch_rgb[i], 230 if season==SEASONS["Winter"] else 140, 1-t)) for i in range(3))
        color = rgb_to_hex(tuple(int(lerp(branch_rgb[i], twig_rgb[i], 1-t)) for i in range(3)))

        # draw line (use round cap by creating wider line)
        self.canvas.create_line(x, y, x2, y2, fill=color, width=max(1,int(thickness * (t))), capstyle=tk.ROUND)

        # occasionally spawn leaves at ends when leaves enabled and depth small
        if self.leaves_var.get() and depth <= 3 and random.random() < 0.35:
            leaf_color = random.choice(season["leaves"])
            # spawn leaf slightly offset
            lx = x2 + random.uniform(-6,6)
            ly = y2 + random.uniform(-6,6)
            self.leaves.append({"x":lx, "y":ly, "vy": random.uniform(0.4, 1.2), "age":0, "color":leaf_color, "r":random.uniform(4,7)})

        # recursive branches: two branches by default
        # vary angle a little per branch
        a = angle * (0.9 + random.uniform(-0.12,0.12))
        shrink_factor = shrink * (0.95 + random.uniform(-0.04,0.04))
        # right
        self._draw_branch(x2, y2, heading - a, depth-1, length * shrink_factor, thickness, angle, shrink, season)
        # left
        self._draw_branch(x2, y2, heading + a, depth-1, length * shrink_factor, thickness, angle, shrink, season)

    def _animate(self):
        # called every frame (~33ms)
        if not self.running:
            return
        # update wind phase
        self.wind_phase += 0.06  # speed of wind change
        # redraw static tree (we redraw full tree each frame for simplicity)
        self.redraw()

        # update & draw leaves
        new_leaves = []
        for leaf in self.leaves:
            # apply wind horizontal push: sinusoidal, dependent on age
            wx = math.sin(self.wind_phase + leaf["age"]*0.05) * (1.5 if self.wind_var.get() else 0.2)
            leaf["x"] += wx
            leaf["y"] += leaf["vy"]
            leaf["vy"] += 0.02  # gravity
            leaf["age"] += 1
            # draw leaf as oval with color
            r = leaf["r"]
            x, y = leaf["x"], leaf["y"]
            # fade with age
            alpha = max(0, 1 - leaf["age"] / 240.0)
            # create oval (no alpha on Tkinter; we will slightly change color brightness instead)
            # compute faded color
            base = leaf["color"]
            try:
                # convert hex -> rgb if needed
                if base.startswith("#"):
                    br = tuple(int(base[i:i+2],16) for i in (1,3,5))
                else:
                    br = tuple(int(base.lstrip("#")[i:i+2],16) for i in (0,2,4))
                faded = tuple(int(lerp(br[i], 20, 1-alpha)) for i in range(3))
                col = rgb_to_hex(faded)
            except Exception:
                col = base
            self.canvas.create_oval(x-r, y-r, x+r, y+r, fill=col, outline="")
            if y < CANVAS_H - 20 and alpha > 0.02:
                new_leaves.append(leaf)
        self.leaves = new_leaves

        # occasionally spawn new leaves from random trunk points when enabled (keeps it lively)
        if self.leaves_var.get() and random.random() < 0.06:
            lx = CANVAS_W//2 + random.uniform(-50,50)
            ly = CANVAS_H - 200 + random.uniform(-10,80)
            season = SEASONS.get(self.season_var.get(), SEASONS["Summer"])
            self.leaves.append({"x":lx, "y":ly, "vy": random.uniform(0.6,1.2), "age":0, "color":random.choice(season["leaves"]), "r":random.uniform(3,6)})

        # schedule next frame
        self.root.after(33, self._animate)

    def save_png(self):
        # Attempt to save canvas to PNG.
        # Use ImageGrab for the canvas bounding box (works on Windows/macOS).
        self.info_label.config(text="Saving PNG...")
        self.root.update_idletasks()
        try:
            # get absolute coordinates of canvas on screen
            x = self.canvas.winfo_rootx()
            y = self.canvas.winfo_rooty()
            w = x + self.canvas.winfo_width()
            h = y + self.canvas.winfo_height()
            img = ImageGrab.grab(bbox=(x, y, w, h))
            # optional trim / pad
            # img = ImageOps.expand(img, border=0, fill=SEASONS[self.season_var.get()]["bg"])
            out_name = "fractal_tree.png"
            img.save(out_name)
            self.info_label.config(text=f"Saved {out_name}")
            print("Saved", out_name)
        except Exception as e:
            # Fallback: try postscript export then convert
            try:
                ps = self.canvas.postscript(colormode='color')
                img = Image.open(io.BytesIO(ps.encode('utf-8')))
                out_name = "fractal_tree.png"
                img.save(out_name)
                self.info_label.config(text=f"Saved {out_name} (via postscript)")
            except Exception as e2:
                self.info_label.config(text=f"Save failed: {e}")
                print("Save failed:", e, e2)

# ---------- Run ----------
def main():
    root = tk.Tk()
    app = FractalApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
