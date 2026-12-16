"""Fullscreen overlay showing a frozen screenshot on which the user drags a rectangle."""
from __future__ import annotations

import tkinter as tk
from typing import Callable

from PIL import Image, ImageEnhance, ImageTk

from .imageops import norm_box


class RegionSelector(tk.Toplevel):
    """Shows ``desktop`` (a grab of every monitor) and returns the selected crop.

    ``on_done(image_or_None)`` is called once: with the cropped image, or None when
    the user pressed Esc / right-clicked.
    """

    def __init__(self, master, desktop: Image.Image, origin: tuple[int, int],
                 on_done: Callable[[Image.Image | None], None]):
        super().__init__(master)
        self.desktop = desktop
        self.on_done = on_done
        self._done = False
        self._start = None

        self.overrideredirect(True)
        self.attributes("-topmost", True)
        ox, oy = origin
        self.geometry(f"{desktop.width}x{desktop.height}{ox:+d}{oy:+d}")

        dim = ImageEnhance.Brightness(desktop).enhance(0.55)
        self._bright = ImageTk.PhotoImage(desktop)
        self._dim = ImageTk.PhotoImage(dim)

        self.canvas = tk.Canvas(self, width=desktop.width, height=desktop.height,
                                highlightthickness=0, cursor="crosshair", bd=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self._dim)
        # The bright image is shown only inside the selection, via a clipped window
        # trick: we redraw a cropped bright image at the selection position.
        self._sel_img = None
        self._sel_photo = None
        self._rect = self.canvas.create_rectangle(0, 0, 0, 0, outline="#ff5252", width=2)
        self._label = self.canvas.create_text(0, 0, anchor=tk.SW, fill="white",
                                              font=("Segoe UI", 10, "bold"))
        # Centre the help text on the primary monitor, which starts at screen (0, 0).
        help_x = -ox + self.winfo_screenwidth() // 2
        self._help = self.canvas.create_text(
            min(max(200, help_x), desktop.width - 200), 30 - oy,
            text="Faites glisser pour sélectionner la zone à capturer  ·  Échap ou clic droit pour annuler",
            fill="white", font=("Segoe UI", 13, "bold"))

        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind("<ButtonPress-3>", lambda e: self._finish(None))
        self.bind("<Escape>", lambda e: self._finish(None))
        self.after(30, self._focus)

    def _focus(self):
        self.lift()
        self.focus_force()
        try:
            self.grab_set()
        except tk.TclError:
            pass

    def _press(self, event):
        self._start = (event.x, event.y)
        self.canvas.itemconfigure(self._help, state=tk.HIDDEN)

    def _drag(self, event):
        if not self._start:
            return
        box = norm_box(*self._start, event.x, event.y)
        left, top, right, bottom = box
        if right - left > 0 and bottom - top > 0:
            crop = self.desktop.crop(box)
            self._sel_photo = ImageTk.PhotoImage(crop)
            if self._sel_img is None:
                self._sel_img = self.canvas.create_image(left, top, anchor=tk.NW, image=self._sel_photo)
            else:
                self.canvas.itemconfigure(self._sel_img, image=self._sel_photo)
                self.canvas.coords(self._sel_img, left, top)
        self.canvas.coords(self._rect, left, top, right, bottom)
        self.canvas.tag_raise(self._rect)
        self.canvas.coords(self._label, left, max(16, top - 4))
        self.canvas.itemconfigure(self._label, text=f"{right - left} × {bottom - top}")
        self.canvas.tag_raise(self._label)

    def _release(self, event):
        if not self._start:
            return
        box = norm_box(*self._start, event.x, event.y)
        self._start = None
        left, top, right, bottom = box
        left, top = max(0, left), max(0, top)
        right, bottom = min(self.desktop.width, right), min(self.desktop.height, bottom)
        if right - left < 5 or bottom - top < 5:
            # A simple click: reset and let the user try again.
            self.canvas.coords(self._rect, 0, 0, 0, 0)
            self.canvas.itemconfigure(self._label, text="")
            return
        self._finish(self.desktop.crop((left, top, right, bottom)))

    def _finish(self, image):
        if self._done:
            return
        self._done = True
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()
        self.on_done(image)
