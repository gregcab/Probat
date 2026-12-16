"""Thin ctypes wrappers around the user-mode Win32 APIs Probat needs.

Everything here works for a standard (non-admin) user. On other platforms the
functions degrade gracefully so the rest of the app can still be developed and
tested.
"""
from __future__ import annotations

import ctypes
import sys
from dataclasses import dataclass

IS_WINDOWS = sys.platform == "win32"

# Modifier flags for RegisterHotKey
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
DWMWA_EXTENDED_FRAME_BOUNDS = 9


@dataclass(frozen=True)
class WindowInfo:
    hwnd: int
    title: str
    left: int
    top: int
    right: int
    bottom: int

    @property
    def bbox(self) -> tuple[int, int, int, int]:
        return (self.left, self.top, self.right, self.bottom)

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top


if IS_WINDOWS:  # pragma: no cover - exercised on Windows only
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    try:
        dwmapi = ctypes.windll.dwmapi
    except OSError:
        dwmapi = None

    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    user32.GetAncestor.restype = wintypes.HWND
    user32.IsWindowVisible.argtypes = [wintypes.HWND]


def set_dpi_aware() -> None:
    """Make screen coordinates match physical pixels on scaled (125%, 150%...) displays."""
    if not IS_WINDOWS:
        return
    try:  # Windows 8.1+: per-monitor aware
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:  # Vista+
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def _window_title(hwnd) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def _window_rect(hwnd) -> tuple[int, int, int, int]:
    rect = wintypes.RECT()
    # The extended frame bounds exclude the invisible resize borders of Win10/11.
    if dwmapi is not None:
        res = dwmapi.DwmGetWindowAttribute(
            wintypes.HWND(hwnd),
            wintypes.DWORD(DWMWA_EXTENDED_FRAME_BOUNDS),
            ctypes.byref(rect),
            ctypes.sizeof(rect),
        )
        if res == 0:
            return rect.left, rect.top, rect.right, rect.bottom
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return rect.left, rect.top, rect.right, rect.bottom


def get_foreground_window() -> WindowInfo | None:
    """Return the window that currently has the keyboard focus."""
    if not IS_WINDOWS:
        return _x11_active_window()
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    root = user32.GetAncestor(hwnd, 2)  # GA_ROOT
    if root:
        hwnd = root
    left, top, right, bottom = _window_rect(hwnd)
    if right <= left or bottom <= top:
        return None
    return WindowInfo(int(hwnd), _window_title(hwnd), left, top, right, bottom)


def get_current_thread_id() -> int:
    if IS_WINDOWS:
        return kernel32.GetCurrentThreadId()
    return 0


def _x11_active_window() -> WindowInfo | None:
    """Best-effort fallback for Linux/X11 (development only), uses xdotool if present."""
    import shutil
    import subprocess

    if not shutil.which("xdotool"):
        return None
    try:
        wid = subprocess.check_output(["xdotool", "getactivewindow"], text=True, timeout=2).strip()
        geo = subprocess.check_output(
            ["xdotool", "getwindowgeometry", "--shell", wid], text=True, timeout=2
        )
        name = subprocess.check_output(["xdotool", "getwindowname", wid], text=True, timeout=2).strip()
    except Exception:
        return None
    vals = dict(line.split("=", 1) for line in geo.splitlines() if "=" in line)
    x, y = int(vals["X"]), int(vals["Y"])
    w, h = int(vals["WIDTH"]), int(vals["HEIGHT"])
    return WindowInfo(int(wid), name, x, y, x + w, y + h)
