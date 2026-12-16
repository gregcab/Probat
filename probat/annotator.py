"""Annotation editor window: rectangle, arrow, highlight, text, blur, mask, crop."""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import simpledialog, ttk
from typing import Callable

from PIL import Image, ImageTk

from .imageops import COLORS, Op, norm_box, render

TOOLS = [
    ("rect", "▭ Cadre", "Encadrer un élément (R)"),
    ("arrow", "➜ Flèche", "Pointer un élément (A)"),
    ("highlight", "▮ Surligner", "Marqueur semi-transparent (H)"),
    ("text", "T Texte", "Cliquer pour ajouter un texte (T)"),
    ("blur", "▒ Flouter", "Masquer mots de passe / données personnelles (B)"),
    ("mask", "■ Masquer", "Recouvrir d'un rectangle plein (M)"),
    ("crop", "⌗ Rogner", "Ne garder que la partie sélectionnée (C)"),
]
SHORTCUTS = {"r": "rect", "a": "arrow", "h": "highlight", "t": "text", "b": "blur", "m": "mask", "c": "crop"}


class Annotator(tk.Toplevel):
    """Modal editor. Calls ``on_save(image)`` when the user saves."""

    def __init__(self, master, image: Image.Image, on_save: Callable[[Image.Image], None],
                 title: str = "Annoter"):
        super().__init__(master)
        self.title(f"Probat – {title}")
        self.on_save = on_save
        self.base = image.convert("RGB")
        self.ops: list[Op] = []
        self.history: list[tuple[Image.Image, list[Op]]] = []  # for undoing crops
        self.tool = tk.StringVar(value="rect")
        self.color = tk.StringVar(value="Rouge")
        self.line_width = tk.IntVar(value=4)
        self.scale = 1.0
        self._start = None
        self._preview = None
        self._photo = None

        self._build()
        self._fit_window()
        for mod in ("Control", "Command") if sys.platform == "darwin" else ("Control",):
            self.bind(f"<{mod}-z>", lambda e: self.undo())
            self.bind(f"<{mod}-s>", lambda e: self.save())
        self.bind("<Return>", lambda e: self.save())
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Key>", self._on_key)
        self.transient(master)
        self.after(50, self._grab)

    def _grab(self):
        try:
            self.grab_set()
            self.focus_force()
        except tk.TclError:
            pass

    # ----- UI ---------------------------------------------------------------
    def _build(self):
        bar = ttk.Frame(self, padding=4)
        bar.pack(side=tk.TOP, fill=tk.X)
        for key, label, tip in TOOLS:
            b = ttk.Radiobutton(bar, text=label, value=key, variable=self.tool, style="Toolbutton")
            b.pack(side=tk.LEFT, padx=1)
        ttk.Separator(bar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)
        ttk.Label(bar, text="Couleur").pack(side=tk.LEFT)
        ttk.Combobox(bar, textvariable=self.color, values=list(COLORS), width=7,
                     state="readonly").pack(side=tk.LEFT, padx=2)
        ttk.Label(bar, text="Épaisseur").pack(side=tk.LEFT, padx=(6, 0))
        ttk.Spinbox(bar, from_=1, to=20, textvariable=self.line_width, width=3).pack(side=tk.LEFT, padx=2)
        ttk.Separator(bar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)
        ttk.Button(bar, text="↶ Annuler", command=self.undo).pack(side=tk.LEFT)

        bottom = ttk.Frame(self, padding=(4, 2, 4, 4))
        bottom.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Button(bottom, text="Fermer", command=self.destroy).pack(side=tk.RIGHT, padx=2)
        ttk.Button(bottom, text="✔ Enregistrer", command=self.save,
                   style="Accent.TButton").pack(side=tk.RIGHT, padx=2)
        self.hint = ttk.Label(bottom, anchor=tk.W, padding=(2, 2))
        self.hint.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.tool.trace_add("write", lambda *_: self._update_hint())
        self._update_hint()

        self.canvas = tk.Canvas(self, bg="#3c3f41", highlightthickness=0, cursor="crosshair")
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind("<Configure>", lambda e: self._redraw())

    def _update_hint(self):
        tip = next(t for k, _, t in TOOLS if k == self.tool.get())
        self.hint.configure(text=f"{tip}   ·   Ctrl+Z annuler   ·   Entrée / Ctrl+S enregistrer   ·   Échap fermer sans enregistrer")

    def _fit_window(self):
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w = min(self.base.width + 40, int(sw * 0.9))
        h = min(self.base.height + 110, int(sh * 0.88))
        self.geometry(f"{max(w, 760)}x{max(h, 420)}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 3)}")

    def _on_key(self, event):
        held = 0x4 | (0x8 if sys.platform == "darwin" else 0)  # Ctrl (and Cmd on a Mac)
        if event.state & held:  # handled by the bindings
            return
        tool = SHORTCUTS.get(event.keysym.lower())
        if tool:
            self.tool.set(tool)

    # ----- rendering -----------------------------------------------------
    def current_image(self) -> Image.Image:
        return render(self.base, self.ops)

    def _redraw(self):
        cw = max(1, self.canvas.winfo_width())
        ch = max(1, self.canvas.winfo_height())
        img = self.current_image()
        self.scale = min(1.0, (cw - 10) / img.width, (ch - 10) / img.height)
        self.scale = max(self.scale, 0.05)
        disp = img if self.scale == 1.0 else img.resize(
            (max(1, int(img.width * self.scale)), max(1, int(img.height * self.scale))),
            Image.Resampling.LANCZOS)
        self._photo = ImageTk.PhotoImage(disp)
        self.canvas.delete("all")
        self.offset = ((cw - disp.width) // 2, (ch - disp.height) // 2)
        self.canvas.create_image(*self.offset, anchor=tk.NW, image=self._photo)

    def _to_image(self, x, y):
        ox, oy = self.offset
        return (x - ox) / self.scale, (y - oy) / self.scale

    # ----- mouse ---------------------------------------------------------------
    def _rgb(self):
        return COLORS.get(self.color.get(), COLORS["Rouge"])

    def _hex(self):
        return "#%02x%02x%02x" % self._rgb()

    def _press(self, event):
        tool = self.tool.get()
        if tool == "text":
            text = simpledialog.askstring("Texte", "Texte à ajouter :", parent=self)
            if text:
                x, y = self._to_image(event.x, event.y)
                size = max(14, int(self.line_width.get()) * 5)
                self._add_op(Op("text", (int(x), int(y), int(x), int(y)), self._rgb(),
                                text=text, extra={"size": size}))
            return
        self._start = (event.x, event.y)

    def _drag(self, event):
        if not self._start:
            return
        if self._preview:
            self.canvas.delete(self._preview)
        x0, y0 = self._start
        tool = self.tool.get()
        if tool == "arrow":
            self._preview = self.canvas.create_line(x0, y0, event.x, event.y, fill=self._hex(),
                                                    width=max(1, self.line_width.get() * self.scale),
                                                    arrow=tk.LAST)
        else:
            dash = (4, 3) if tool in ("crop", "blur", "mask") else None
            color = "#ffffff" if tool == "crop" else self._hex()
            self._preview = self.canvas.create_rectangle(x0, y0, event.x, event.y, outline=color,
                                                         width=2, dash=dash)

    def _release(self, event):
        if not self._start:
            return
        x0, y0 = self._to_image(*self._start)
        x1, y1 = self._to_image(event.x, event.y)
        self._start = None
        if self._preview:
            self.canvas.delete(self._preview)
            self._preview = None
        if abs(x1 - x0) < 3 and abs(y1 - y0) < 3:
            return
        tool = self.tool.get()
        if tool == "crop":
            self.crop(norm_box(x0, y0, x1, y1))
            return
        box = (int(x0), int(y0), int(x1), int(y1))
        self._add_op(Op(tool, box, self._rgb(), int(self.line_width.get())))

    # ----- edit actions ------------------------------------------------------
    def _add_op(self, op: Op):
        self.ops.append(op)
        self._redraw()

    def crop(self, box):
        img = self.current_image()
        left, top, right, bottom = box
        left, top = max(0, left), max(0, top)
        right, bottom = min(img.width, right), min(img.height, bottom)
        if right - left < 2 or bottom - top < 2:
            return
        self.history.append((self.base, self.ops))
        self.base = img.crop((left, top, right, bottom))
        self.ops = []
        self._redraw()

    def undo(self):
        if self.ops:
            self.ops.pop()
        elif self.history:
            self.base, self.ops = self.history.pop()
        self._redraw()

    def save(self):
        img = self.current_image()
        self.destroy()
        self.on_save(img)
