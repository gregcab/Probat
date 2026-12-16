"""Screen grabbing: full virtual desktop, active window, or a rectangle."""
from __future__ import annotations

import ctypes
from dataclasses import dataclass

from PIL import Image, ImageGrab

from . import winapi


@dataclass
class Capture:
    image: Image.Image
    mode: str  # "area", "window" or "screen"
    window_title: str = ""


def virtual_screen_origin() -> tuple[int, int]:
    """Top-left of the virtual desktop (negative when a monitor is left/above the primary)."""
    if winapi.IS_WINDOWS:  # pragma: no cover
        gsm = ctypes.windll.user32.GetSystemMetrics
        return gsm(76), gsm(77)  # SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN
    return 0, 0


def grab_desktop() -> tuple[Image.Image, tuple[int, int]]:
    """Grab every monitor at once. Returns the image and its origin in screen coords."""
    if winapi.IS_WINDOWS:  # pragma: no cover
        img = ImageGrab.grab(all_screens=True)
    else:
        img = ImageGrab.grab()
    return img.convert("RGB"), virtual_screen_origin()


def crop_screen_rect(desktop: Image.Image, origin: tuple[int, int],
                     bbox: tuple[int, int, int, int]) -> Image.Image:
    """Crop a rectangle given in screen coordinates out of a desktop grab, clamped to it."""
    ox, oy = origin
    left, top, right, bottom = bbox
    left, right = sorted((left - ox, right - ox))
    top, bottom = sorted((top - oy, bottom - oy))
    left = max(0, left)
    top = max(0, top)
    right = min(desktop.width, right)
    bottom = min(desktop.height, bottom)
    if right - left < 1 or bottom - top < 1:
        raise ValueError("La zone sélectionnée est en dehors de l'écran")
    return desktop.crop((left, top, right, bottom))


def capture_screen() -> Capture:
    img, _ = grab_desktop()
    return Capture(img, "screen", "Plein écran")


def capture_active_window() -> Capture:
    info = winapi.get_foreground_window()
    desktop, origin = grab_desktop()
    if info is None:
        return Capture(desktop, "screen", "Plein écran (aucune fenêtre active trouvée)")
    try:
        img = crop_screen_rect(desktop, origin, info.bbox)
    except ValueError:
        return Capture(desktop, "screen", info.title)
    return Capture(img, "window", info.title)
