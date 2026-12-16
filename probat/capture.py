"""Screen grabbing: full virtual desktop, active window, or a rectangle."""
from __future__ import annotations

import ctypes
from dataclasses import dataclass

from PIL import Image, ImageGrab

from . import macapi, winapi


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
    if macapi.IS_MAC:  # pragma: no cover
        return Capture(macapi.capture_all_displays(), "screen", "Plein écran")
    img, _ = grab_desktop()
    return Capture(img, "screen", "Plein écran")


def active_window_title(exclude: str = "") -> str:
    """Title of the window the user is working in ('' if unknown or if it is ``exclude``)."""
    try:
        if macapi.IS_MAC:  # pragma: no cover
            win = macapi.frontmost_window()
            title = macapi.window_label(win) if win else ""
        else:
            info = winapi.get_foreground_window()
            title = info.title if info else ""
    except Exception:
        return ""
    return "" if exclude and exclude in title else title


def capture_area_native() -> Capture | None:  # pragma: no cover - macOS only
    """macOS: the system's own area selection. None if the user cancelled."""
    title = active_window_title()
    img = macapi.capture_area()
    return Capture(img, "area", title) if img is not None else None


def _capture_active_window_mac() -> Capture:  # pragma: no cover - macOS only
    win = macapi.frontmost_window()
    if win is not None:
        img = macapi.capture_window(win.window_id)
        if img is not None:
            return Capture(img, "window", macapi.window_label(win))
    return Capture(macapi.capture_all_displays(), "screen", "Plein écran (aucune fenêtre active trouvée)")


def capture_active_window() -> Capture:
    if macapi.IS_MAC:  # pragma: no cover
        return _capture_active_window_mac()
    info = winapi.get_foreground_window()
    desktop, origin = grab_desktop()
    if info is None:
        return Capture(desktop, "screen", "Plein écran (aucune fenêtre active trouvée)")
    try:
        img = crop_screen_rect(desktop, origin, info.bbox)
    except ValueError:
        return Capture(desktop, "screen", info.title)
    return Capture(img, "window", info.title)
