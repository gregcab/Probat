"""macOS integration through ctypes (no third-party dependency).

* Active window: CoreGraphics window list (front-to-back order).
* Captures: the built-in ``screencapture`` tool, which handles Retina displays,
  several monitors and the native area selection.
* Screen Recording permission (macOS 10.15+): without it ``screencapture`` silently
  returns only the wallpaper, so the app checks it first.
"""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

IS_MAC = sys.platform == "darwin"

SCREEN_RECORDING_SETTINGS = (
    "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture"
)


@dataclass(frozen=True)
class MacWindow:
    window_id: int
    pid: int
    title: str
    owner: str
    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True)
class DisplayRect:
    """A display's bounds in points, in global coordinates (main display at 0,0)."""
    x: float
    y: float
    width: float
    height: float


# --------------------------------------------------------------------------- pure helpers
def stitch_displays(shots: list[tuple[Image.Image, DisplayRect]]) -> Image.Image:
    """Assemble one screenshot per display into a single image of the whole desktop.

    Each image is in pixels, each rect in points. The canvas uses the largest pixel
    density (Retina = 2), so no display is downscaled.
    """
    if not shots:
        raise ValueError("Aucun écran à assembler")
    if len(shots) == 1:
        return shots[0][0].convert("RGB")
    scale = max(img.width / r.width for img, r in shots if r.width > 0)
    min_x = min(r.x for _, r in shots)
    min_y = min(r.y for _, r in shots)
    max_x = max(r.x + r.width for _, r in shots)
    max_y = max(r.y + r.height for _, r in shots)
    canvas = Image.new("RGB", (round((max_x - min_x) * scale), round((max_y - min_y) * scale)), "black")
    for img, r in shots:
        size = (round(r.width * scale), round(r.height * scale))
        part = img.convert("RGB")
        if part.size != size:
            part = part.resize(size, Image.Resampling.LANCZOS)
        canvas.paste(part, (round((r.x - min_x) * scale), round((r.y - min_y) * scale)))
    return canvas


def pick_front_window(windows: list[dict], own_pid: int) -> dict | None:
    """Choose the active window from CGWindowList entries (front-to-back order)."""
    for w in windows:
        if w.get("layer", 0) != 0 or w.get("pid") == own_pid:
            continue
        if w.get("alpha", 1.0) <= 0.01:
            continue
        if w.get("width", 0) < 50 or w.get("height", 0) < 50:
            continue
        return w
    return None


# --------------------------------------------------------------------------- ctypes setup
if IS_MAC:  # pragma: no cover - exercised on macOS only
    from ctypes import POINTER, Structure, byref, c_bool, c_char_p, c_double, c_int32, c_long, c_uint32, c_void_p

    _cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    _cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")

    class CGPoint(Structure):
        _fields_ = [("x", c_double), ("y", c_double)]

    class CGSize(Structure):
        _fields_ = [("width", c_double), ("height", c_double)]

    class CGRect(Structure):
        _fields_ = [("origin", CGPoint), ("size", CGSize)]

    _cf.CFArrayGetCount.argtypes = [c_void_p]
    _cf.CFArrayGetCount.restype = c_long
    _cf.CFArrayGetValueAtIndex.argtypes = [c_void_p, c_long]
    _cf.CFArrayGetValueAtIndex.restype = c_void_p
    _cf.CFDictionaryGetValue.argtypes = [c_void_p, c_void_p]
    _cf.CFDictionaryGetValue.restype = c_void_p
    _cf.CFNumberGetValue.argtypes = [c_void_p, c_int32, c_void_p]
    _cf.CFNumberGetValue.restype = c_bool
    _cf.CFStringGetLength.argtypes = [c_void_p]
    _cf.CFStringGetLength.restype = c_long
    _cf.CFStringGetMaximumSizeForEncoding.argtypes = [c_long, c_uint32]
    _cf.CFStringGetMaximumSizeForEncoding.restype = c_long
    _cf.CFStringGetCString.argtypes = [c_void_p, c_char_p, c_long, c_uint32]
    _cf.CFStringGetCString.restype = c_bool
    _cf.CFRelease.argtypes = [c_void_p]

    _cg.CGWindowListCopyWindowInfo.argtypes = [c_uint32, c_uint32]
    _cg.CGWindowListCopyWindowInfo.restype = c_void_p
    _cg.CGRectMakeWithDictionaryRepresentation.argtypes = [c_void_p, POINTER(CGRect)]
    _cg.CGRectMakeWithDictionaryRepresentation.restype = c_bool
    _cg.CGGetActiveDisplayList.argtypes = [c_uint32, POINTER(c_uint32), POINTER(c_uint32)]
    _cg.CGGetActiveDisplayList.restype = c_int32
    _cg.CGDisplayBounds.argtypes = [c_uint32]
    _cg.CGDisplayBounds.restype = CGRect

    def _key(name: str) -> int:
        return c_void_p.in_dll(_cg, name).value

    _K_NUMBER = _key("kCGWindowNumber")
    _K_PID = _key("kCGWindowOwnerPID")
    _K_LAYER = _key("kCGWindowLayer")
    _K_BOUNDS = _key("kCGWindowBounds")
    _K_NAME = _key("kCGWindowName")
    _K_OWNER = _key("kCGWindowOwnerName")
    _K_ALPHA = _key("kCGWindowAlpha")

    _kCFNumberSInt64Type = 4
    _kCFNumberFloat64Type = 6
    _kCFStringEncodingUTF8 = 0x08000100
    _kCGWindowListOptionOnScreenOnly = 1 << 0
    _kCGWindowListExcludeDesktopElements = 1 << 4

    def _cf_int(ref) -> int | None:
        if not ref:
            return None
        val = ctypes.c_int64()
        return val.value if _cf.CFNumberGetValue(ref, _kCFNumberSInt64Type, byref(val)) else None

    def _cf_float(ref) -> float | None:
        if not ref:
            return None
        val = ctypes.c_double()
        return val.value if _cf.CFNumberGetValue(ref, _kCFNumberFloat64Type, byref(val)) else None

    def _cf_str(ref) -> str:
        if not ref:
            return ""
        size = _cf.CFStringGetMaximumSizeForEncoding(_cf.CFStringGetLength(ref), _kCFStringEncodingUTF8) + 1
        buf = ctypes.create_string_buffer(size)
        if _cf.CFStringGetCString(ref, buf, size, _kCFStringEncodingUTF8):
            return buf.value.decode("utf-8", "replace")
        return ""


def list_windows() -> list[dict]:
    """On-screen windows, front to back, as plain dicts."""
    if not IS_MAC:
        return []
    arr = _cg.CGWindowListCopyWindowInfo(
        _kCGWindowListOptionOnScreenOnly | _kCGWindowListExcludeDesktopElements, 0)
    if not arr:
        return []
    result = []
    try:
        for i in range(_cf.CFArrayGetCount(arr)):
            d = _cf.CFArrayGetValueAtIndex(arr, i)
            rect = CGRect()
            bounds = _cf.CFDictionaryGetValue(d, _K_BOUNDS)
            if not bounds or not _cg.CGRectMakeWithDictionaryRepresentation(bounds, byref(rect)):
                continue
            alpha = _cf_float(_cf.CFDictionaryGetValue(d, _K_ALPHA))
            result.append({
                "id": _cf_int(_cf.CFDictionaryGetValue(d, _K_NUMBER)) or 0,
                "pid": _cf_int(_cf.CFDictionaryGetValue(d, _K_PID)) or 0,
                "layer": _cf_int(_cf.CFDictionaryGetValue(d, _K_LAYER)) or 0,
                "alpha": 1.0 if alpha is None else alpha,
                "title": _cf_str(_cf.CFDictionaryGetValue(d, _K_NAME)),
                "owner": _cf_str(_cf.CFDictionaryGetValue(d, _K_OWNER)),
                "x": rect.origin.x, "y": rect.origin.y,
                "width": rect.size.width, "height": rect.size.height,
            })
    finally:
        _cf.CFRelease(arr)
    return result


def frontmost_window() -> MacWindow | None:
    """The window the user is working in (Probat's own windows are ignored)."""
    w = pick_front_window(list_windows(), os.getpid())
    if w is None:
        return None
    return MacWindow(w["id"], w["pid"], w["title"], w["owner"], w["x"], w["y"], w["width"], w["height"])


def window_label(win: MacWindow) -> str:
    """'App – Title', or just the app name when the title is hidden (no permission)."""
    if win.title and win.owner and win.title != win.owner:
        return f"{win.owner} – {win.title}"
    return win.title or win.owner


def displays() -> list[DisplayRect]:
    if not IS_MAC:
        return []
    ids = (ctypes.c_uint32 * 16)()
    count = ctypes.c_uint32()
    if _cg.CGGetActiveDisplayList(16, ids, byref(count)) != 0:
        return []
    rects = []
    for i in range(count.value):
        r = _cg.CGDisplayBounds(ids[i])
        rects.append(DisplayRect(r.origin.x, r.origin.y, r.size.width, r.size.height))
    return rects


# --------------------------------------------------------------------------- permission
def has_screen_access() -> bool:
    if not IS_MAC:
        return True
    try:
        fn = _cg.CGPreflightScreenCaptureAccess
    except AttributeError:  # macOS < 10.15: no permission needed
        return True
    fn.restype = ctypes.c_bool
    return bool(fn())


def request_screen_access() -> bool:
    """Ask macOS to show its permission prompt (only shown once per app)."""
    if not IS_MAC:
        return True
    try:
        fn = _cg.CGRequestScreenCaptureAccess
    except AttributeError:
        return True
    fn.restype = ctypes.c_bool
    return bool(fn())


def open_screen_recording_settings() -> None:
    subprocess.Popen(["open", SCREEN_RECORDING_SETTINGS])


# --------------------------------------------------------------------------- captures
def _screencapture(args: list[str], count: int = 1) -> list[Image.Image] | None:
    """Run screencapture; returns the images, or None if the user cancelled."""
    with tempfile.TemporaryDirectory(prefix="probat") as tmp:
        files = [str(Path(tmp) / f"shot{i}.png") for i in range(count)]
        subprocess.run(["screencapture", *args, *files], check=False)
        images = []
        for f in files:
            p = Path(f)
            if not p.exists() or p.stat().st_size == 0:
                continue
            with Image.open(p) as im:
                images.append(im.convert("RGB"))
        return images or None


def capture_area() -> Image.Image | None:
    """Native macOS selection (crosshair, Esc cancels)."""
    shots = _screencapture(["-i", "-x"])
    return shots[0] if shots else None


def capture_window(window_id: int) -> Image.Image | None:
    shots = _screencapture(["-x", "-o", "-l", str(window_id)])
    return shots[0] if shots else None


def capture_all_displays() -> Image.Image:
    rects = displays()
    shots = _screencapture(["-x"], count=max(1, len(rects)))
    if not shots:
        raise RuntimeError("La capture d'écran a échoué")
    if len(shots) != len(rects):
        return shots[0]
    return stitch_displays(list(zip(shots, rects)))
