"""Global hotkeys: Win32 RegisterHotKey on Windows, Carbon RegisterEventHotKey on macOS.

RegisterHotKey does not need administrator rights and does not install a
low-level keyboard hook, which corporate security tools usually tolerate.
"""
from __future__ import annotations

import ctypes
import sys
import threading
from typing import Callable

from . import winapi

# Named keys accepted in a hotkey string -> canonical name.
_KEY_ALIASES = {
    "PRINTSCREEN": "PRINTSCREEN", "PRTSC": "PRINTSCREEN", "SNAPSHOT": "PRINTSCREEN",
    "IMPR": "PRINTSCREEN", "IMPRECRAN": "PRINTSCREEN",
    "SPACE": "SPACE", "ESPACE": "SPACE", "INSERT": "INSERT", "INSER": "INSERT",
    "HOME": "HOME", "END": "END", "PAGEUP": "PAGEUP", "PAGEDOWN": "PAGEDOWN", "PAUSE": "PAUSE",
}
for _i in range(1, 25):
    _KEY_ALIASES[f"F{_i}"] = f"F{_i}"

# Windows virtual key codes.
_VK_NAMED = {
    "PRINTSCREEN": 0x2C, "SPACE": 0x20, "INSERT": 0x2D, "HOME": 0x24, "END": 0x23,
    "PAGEUP": 0x21, "PAGEDOWN": 0x22, "PAUSE": 0x13,
}
for _i in range(1, 25):
    _VK_NAMED[f"F{_i}"] = 0x70 + _i - 1

# Modifier spellings -> canonical modifier.
_MOD_ALIASES = {
    "CTRL": "ctrl", "CONTROL": "ctrl", "CTL": "ctrl", "⌃": "ctrl",
    "SHIFT": "shift", "MAJ": "shift", "⇧": "shift",
    "ALT": "alt", "OPTION": "alt", "OPT": "alt", "⌥": "alt",
    "WIN": "cmd", "CMD": "cmd", "COMMAND": "cmd", "COMMANDE": "cmd", "⌘": "cmd",
}
_MAC_SYMBOLS = {"ctrl": "⌃", "alt": "⌥", "shift": "⇧", "cmd": "⌘"}

_WIN_MODS = {
    "ctrl": winapi.MOD_CONTROL, "shift": winapi.MOD_SHIFT,
    "alt": winapi.MOD_ALT, "cmd": winapi.MOD_WIN,
}


class HotkeyError(ValueError):
    pass


def split_hotkey(text: str) -> tuple[frozenset[str], str]:
    """'Ctrl+Maj+A' / 'Ctrl+Option+F5' / '⌃⌥A' -> ({'ctrl', 'shift'}, 'A')."""
    if not text or not text.strip():
        raise HotkeyError("Raccourci vide")
    for sym in _MAC_SYMBOLS.values():
        text = text.replace(sym, sym + "+")
    parts = [p.strip().upper() for p in text.replace("-", "+").split("+") if p.strip()]
    mods: set[str] = set()
    key = None
    for part in parts:
        if part in _MOD_ALIASES:
            mods.add(_MOD_ALIASES[part])
        elif key is None:
            if len(part) == 1 and (part.isalpha() or part.isdigit()) and part.isascii():
                key = part
            elif part in _KEY_ALIASES:
                key = _KEY_ALIASES[part]
            else:
                raise HotkeyError(f"Touche inconnue : {part}")
        else:
            raise HotkeyError(f"Une seule touche (hors Ctrl/Maj/Alt/Cmd) est permise : {text}")
    if key is None:
        raise HotkeyError(f"Aucune touche dans le raccourci : {text}")
    if not mods and len(key) == 1:
        raise HotkeyError("Une lettre ou un chiffre doit être combiné avec Ctrl, Alt (Option), Maj ou Cmd")
    return frozenset(mods), key


def parse_hotkey(text: str) -> tuple[int, int]:
    """Parse 'Ctrl+Maj+A' (or 'Ctrl+Shift+A') into Windows (modifiers, virtual key code)."""
    mods, key = split_hotkey(text)
    flags = 0
    for m in mods:
        flags |= _WIN_MODS[m]
    return flags, (ord(key) if len(key) == 1 else _VK_NAMED[key])


def format_hotkey(text: str, mac: bool | None = None) -> str:
    """Text shown to the user: '⌃⌥A' on a Mac, unchanged elsewhere."""
    if mac is None:
        mac = sys.platform == "darwin"
    if not mac:
        return text
    try:
        mods, key = split_hotkey(text)
    except HotkeyError:
        return text
    order = ("ctrl", "alt", "shift", "cmd")
    return "".join(_MAC_SYMBOLS[m] for m in order if m in mods) + key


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
        self._mac = None  # MacHotkeys on macOS

    def start(self, bindings: dict[str, Callable[[], None]]) -> list[str]:
        """Register ``{'Ctrl+Maj+A': callback}``. Returns a list of error messages."""
        self.stop()
        self.errors = []
        if sys.platform == "darwin":  # pragma: no cover - macOS only
            from .hotkeys_mac import MacHotkeys
            if self._mac is None:
                self._mac = MacHotkeys()
            self.errors = self._mac.start(bindings)
            return self.errors
        if not winapi.IS_WINDOWS:
            self.errors.append("Les raccourcis globaux ne fonctionnent que sous Windows et macOS.")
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
        if self._mac is not None:  # pragma: no cover - macOS only
            self._mac.stop()
        if self._thread and self._thread.is_alive() and winapi.IS_WINDOWS:
            winapi.user32.PostThreadMessageW(self._thread_id, winapi.WM_QUIT, 0, 0)
            self._thread.join(timeout=2)
        self._thread = None
