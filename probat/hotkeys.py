"""Global hotkeys based on Win32 RegisterHotKey.

RegisterHotKey does not need administrator rights and does not install a
low-level keyboard hook, which corporate security tools usually tolerate.
"""
from __future__ import annotations

import ctypes
import threading
from typing import Callable

from . import winapi

# Virtual key codes for the keys we accept in a hotkey string.
_VK_NAMED = {
    "PRINTSCREEN": 0x2C, "PRTSC": 0x2C, "SNAPSHOT": 0x2C,
    "IMPR": 0x2C, "IMPRECRAN": 0x2C,
    "SPACE": 0x20, "ESPACE": 0x20, "INSERT": 0x2D, "INSER": 0x2D, "HOME": 0x24, "END": 0x23,
    "PAGEUP": 0x21, "PAGEDOWN": 0x22, "PAUSE": 0x13,
}
for _i in range(1, 25):
    _VK_NAMED[f"F{_i}"] = 0x70 + _i - 1

_MODS = {
    "CTRL": winapi.MOD_CONTROL, "CONTROL": winapi.MOD_CONTROL,
    "SHIFT": winapi.MOD_SHIFT, "MAJ": winapi.MOD_SHIFT,
    "ALT": winapi.MOD_ALT,
    "WIN": winapi.MOD_WIN,
}


class HotkeyError(ValueError):
    pass


def parse_hotkey(text: str) -> tuple[int, int]:
    """Parse 'Ctrl+Maj+A' (or 'Ctrl+Shift+A') into (modifiers, virtual key code)."""
    if not text or not text.strip():
        raise HotkeyError("Raccourci vide")
    parts = [p.strip().upper() for p in text.replace("-", "+").split("+") if p.strip()]
    mods = 0
    key = None
    for part in parts:
        if part in _MODS:
            mods |= _MODS[part]
        elif key is None:
            if len(part) == 1 and (part.isalpha() or part.isdigit()):
                key = ord(part)
            elif part in _VK_NAMED:
                key = _VK_NAMED[part]
            else:
                raise HotkeyError(f"Touche inconnue : {part}")
        else:
            raise HotkeyError(f"Une seule touche (hors Ctrl/Maj/Alt/Win) est permise : {text}")
    if key is None:
        raise HotkeyError(f"Aucune touche dans le raccourci : {text}")
    if mods == 0 and key not in _VK_NAMED.values():
        raise HotkeyError("Une lettre ou un chiffre doit être combiné avec Ctrl, Alt, Maj ou Win")
    return mods, key


class HotkeyManager:
    """Registers hotkeys on a dedicated thread and calls back when pressed.

    Callbacks run on the hotkey thread: the GUI must marshal them to its own
    thread (the app does it with a queue polled by Tk's ``after``).
    """

    def __init__(self) -> None:
        self._thread: threading.Thread | None = None
        self._thread_id = 0
        self._callbacks: dict[int, Callable[[], None]] = {}
        self.errors: list[str] = []
        self._ready = threading.Event()

    def start(self, bindings: dict[str, Callable[[], None]]) -> list[str]:
        """Register ``{'Ctrl+Maj+A': callback}``. Returns a list of error messages."""
        self.stop()
        self.errors = []
        if not winapi.IS_WINDOWS:
            self.errors.append("Les raccourcis globaux ne fonctionnent que sous Windows.")
            return self.errors
        parsed = []
        for text, cb in bindings.items():
            try:
                parsed.append((text, *parse_hotkey(text), cb))
            except HotkeyError as exc:
                self.errors.append(str(exc))
        self._ready.clear()
        self._thread = threading.Thread(target=self._run, args=(parsed,), daemon=True, name="hotkeys")
        self._thread.start()
        self._ready.wait(timeout=2)
        return self.errors

    def _run(self, parsed) -> None:  # pragma: no cover - Windows only
        from ctypes import wintypes

        user32 = winapi.user32
        self._thread_id = winapi.get_current_thread_id()
        registered = []
        for idx, (text, mods, vk, cb) in enumerate(parsed, start=1):
            if user32.RegisterHotKey(None, idx, mods | winapi.MOD_NOREPEAT, vk):
                self._callbacks[idx] = cb
                registered.append(idx)
            else:
                self.errors.append(f"{text} est déjà utilisé par une autre application")
        self._ready.set()
        msg = wintypes.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == winapi.WM_HOTKEY:
                    cb = self._callbacks.get(int(msg.wParam))
                    if cb:
                        try:
                            cb()
                        except Exception:  # never kill the hotkey thread
                            pass
        finally:
            for idx in registered:
                user32.UnregisterHotKey(None, idx)
            self._callbacks.clear()

    def stop(self) -> None:
        if self._thread and self._thread.is_alive() and winapi.IS_WINDOWS:
            winapi.user32.PostThreadMessageW(self._thread_id, winapi.WM_QUIT, 0, 0)
            self._thread.join(timeout=2)
        self._thread = None
