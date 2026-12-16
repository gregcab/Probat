"""Global hotkeys on macOS with Carbon RegisterEventHotKey (via ctypes).

RegisterEventHotKey needs no Accessibility or Input Monitoring permission. The
callback runs on the main (Tk) thread when the hotkey is pressed in any app.

Mac key codes are *positions* on the keyboard: on a French AZERTY keyboard the key
labelled "A" has the code of the QWERTY "Q". The letter -> key code table is
therefore built from the current keyboard layout (UCKeyTranslate), with the US
QWERTY table as a fallback.
"""
from __future__ import annotations

import ctypes
import sys
from typing import Callable

from .hotkeys import HotkeyError, split_hotkey

# Carbon modifier flags
CMD_KEY = 0x0100
SHIFT_KEY = 0x0200
OPTION_KEY = 0x0800
CONTROL_KEY = 0x1000
_MODS = {"cmd": CMD_KEY, "shift": SHIFT_KEY, "alt": OPTION_KEY, "ctrl": CONTROL_KEY}

# US QWERTY (ANSI) virtual key codes, used as a fallback.
ANSI_KEYCODES = {
    "A": 0x00, "S": 0x01, "D": 0x02, "F": 0x03, "H": 0x04, "G": 0x05, "Z": 0x06, "X": 0x07,
    "C": 0x08, "V": 0x09, "B": 0x0B, "Q": 0x0C, "W": 0x0D, "E": 0x0E, "R": 0x0F, "Y": 0x10,
    "T": 0x11, "1": 0x12, "2": 0x13, "3": 0x14, "4": 0x15, "6": 0x16, "5": 0x17, "9": 0x19,
    "7": 0x1A, "8": 0x1C, "0": 0x1D, "O": 0x1F, "U": 0x20, "I": 0x22, "P": 0x23, "L": 0x25,
    "J": 0x26, "K": 0x28, "N": 0x2D, "M": 0x2E,
}
NAMED_KEYCODES = {
    "F1": 0x7A, "F2": 0x78, "F3": 0x63, "F4": 0x76, "F5": 0x60, "F6": 0x61, "F7": 0x62,
    "F8": 0x64, "F9": 0x65, "F10": 0x6D, "F11": 0x67, "F12": 0x6F, "F13": 0x69,
    "F14": 0x6B, "F15": 0x71, "F16": 0x6A, "F17": 0x40, "F18": 0x4F, "F19": 0x50,
    "F20": 0x5A, "SPACE": 0x31, "HOME": 0x73, "END": 0x77, "PAGEUP": 0x74,
    "PAGEDOWN": 0x79, "INSERT": 0x72,
}


def mac_hotkey(text: str, keymap: dict[str, int] | None = None) -> tuple[int, int]:
    """'Ctrl+Option+A' -> (Carbon modifiers, key code) for the given layout table."""
    mods, key = split_hotkey(text)
    flags = 0
    for m in mods:
        flags |= _MODS[m]
    if len(key) == 1:
        table = keymap or ANSI_KEYCODES
        code = table.get(key, ANSI_KEYCODES.get(key))
    else:
        code = NAMED_KEYCODES.get(key)
    if code is None:
        raise HotkeyError(f"Touche non disponible sur Mac : {key}")
    return flags, code


def _fourcc(code: str) -> int:
    return int.from_bytes(code.encode("ascii"), "big")


if sys.platform == "darwin":  # pragma: no cover - macOS only
    from ctypes import CFUNCTYPE, POINTER, Structure, byref, c_int32, c_uint8, c_uint16, c_uint32, c_ulong, c_void_p

    _carbon = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
    _cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")

    class EventTypeSpec(Structure):
        _fields_ = [("eventClass", c_uint32), ("eventKind", c_uint32)]

    class EventHotKeyID(Structure):
        _fields_ = [("signature", c_uint32), ("id", c_uint32)]

    EventHandlerProc = CFUNCTYPE(c_int32, c_void_p, c_void_p, c_void_p)

    _carbon.GetApplicationEventTarget.restype = c_void_p
    _carbon.InstallEventHandler.argtypes = [c_void_p, EventHandlerProc, c_ulong,
                                            POINTER(EventTypeSpec), c_void_p, POINTER(c_void_p)]
    _carbon.InstallEventHandler.restype = c_int32
    _carbon.RemoveEventHandler.argtypes = [c_void_p]
    _carbon.RemoveEventHandler.restype = c_int32
    _carbon.RegisterEventHotKey.argtypes = [c_uint32, c_uint32, EventHotKeyID, c_void_p,
                                            c_uint32, POINTER(c_void_p)]
    _carbon.RegisterEventHotKey.restype = c_int32
    _carbon.UnregisterEventHotKey.argtypes = [c_void_p]
    _carbon.UnregisterEventHotKey.restype = c_int32
    _carbon.GetEventParameter.argtypes = [c_void_p, c_uint32, c_uint32, c_void_p, c_ulong,
                                          c_void_p, c_void_p]
    _carbon.GetEventParameter.restype = c_int32

    _carbon.TISCopyCurrentKeyboardLayoutInputSource.restype = c_void_p
    _carbon.TISGetInputSourceProperty.argtypes = [c_void_p, c_void_p]
    _carbon.TISGetInputSourceProperty.restype = c_void_p
    _carbon.LMGetKbdType.restype = c_uint8
    _carbon.UCKeyTranslate.argtypes = [c_void_p, c_uint16, c_uint16, c_uint32, c_uint32, c_uint32,
                                       POINTER(c_uint32), c_ulong, POINTER(c_ulong), POINTER(c_uint16)]
    _carbon.UCKeyTranslate.restype = c_int32
    _cf.CFDataGetBytePtr.argtypes = [c_void_p]
    _cf.CFDataGetBytePtr.restype = c_void_p
    _cf.CFRelease.argtypes = [c_void_p]

    _K_EVENT_CLASS_KEYBOARD = _fourcc("keyb")
    _K_EVENT_HOTKEY_PRESSED = 5
    _K_PARAM_DIRECT_OBJECT = _fourcc("----")
    _TYPE_HOTKEY_ID = _fourcc("hkid")
    _SIGNATURE = _fourcc("PRBT")


def current_layout_keymap() -> dict[str, int]:
    """Letter/digit -> key code for the active keyboard layout (empty if unknown)."""
    if sys.platform != "darwin":
        return {}
    keymap: dict[str, int] = {}
    try:  # pragma: no cover - macOS only
        source = _carbon.TISCopyCurrentKeyboardLayoutInputSource()
        if not source:
            return {}
        try:
            prop = ctypes.c_void_p.in_dll(_carbon, "kTISPropertyUnicodeKeyLayoutData").value
            data = _carbon.TISGetInputSourceProperty(source, prop)
            if not data:
                return {}
            layout = _cf.CFDataGetBytePtr(data)
            kbd_type = _carbon.LMGetKbdType()
            for code in range(128):
                dead = c_uint32(0)
                length = c_ulong(0)
                buf = (c_uint16 * 4)()
                status = _carbon.UCKeyTranslate(layout, code, 3, 0, kbd_type, 1,  # kUCKeyActionDisplay
                                                byref(dead), 4, byref(length), buf)
                if status == 0 and length.value == 1:
                    ch = chr(buf[0]).upper()
                    if ch.isascii() and (ch.isalpha() or ch.isdigit()) and ch not in keymap:
                        keymap[ch] = code
        finally:
            _cf.CFRelease(source)
    except Exception:
        return {}
    return keymap


class MacHotkeys:  # pragma: no cover - macOS only
    """Registers Carbon hotkeys. Must be used from the main thread."""

    def __init__(self) -> None:
        self._handler_ref = None
        self._proc = None  # keep the ctypes callback alive
        self._hotkeys: list = []
        self._callbacks: dict[int, Callable[[], None]] = {}

    def _on_event(self, _call_ref, event, _user_data) -> int:
        hk = EventHotKeyID()
        status = _carbon.GetEventParameter(event, _K_PARAM_DIRECT_OBJECT, _TYPE_HOTKEY_ID, None,
                                           ctypes.sizeof(hk), None, byref(hk))
        if status == 0:
            cb = self._callbacks.get(hk.id)
            if cb:
                try:
                    cb()
                except Exception:
                    pass
        return 0

    def _install_handler(self) -> None:
        if self._handler_ref is not None:
            return
        self._proc = EventHandlerProc(self._on_event)
        spec = EventTypeSpec(_K_EVENT_CLASS_KEYBOARD, _K_EVENT_HOTKEY_PRESSED)
        ref = c_void_p()
        status = _carbon.InstallEventHandler(_carbon.GetApplicationEventTarget(), self._proc, 1,
                                             byref(spec), None, byref(ref))
        if status != 0:
            raise OSError(f"InstallEventHandler: {status}")
        self._handler_ref = ref

    def start(self, bindings: dict[str, Callable[[], None]]) -> list[str]:
        self.stop()
        errors: list[str] = []
        try:
            self._install_handler()
        except OSError as exc:
            return [f"Raccourcis indisponibles : {exc}"]
        keymap = current_layout_keymap()
        target = _carbon.GetApplicationEventTarget()
        for idx, (text, cb) in enumerate(bindings.items(), start=1):
            try:
                mods, code = mac_hotkey(text, keymap)
            except HotkeyError as exc:
                errors.append(str(exc))
                continue
            ref = c_void_p()
            status = _carbon.RegisterEventHotKey(code, mods, EventHotKeyID(_SIGNATURE, idx),
                                                 target, 0, byref(ref))
            if status == 0:
                self._hotkeys.append(ref)
                self._callbacks[idx] = cb
            else:
                errors.append(f"{text} est déjà utilisé par une autre application")
        return errors

    def stop(self) -> None:
        for ref in self._hotkeys:
            _carbon.UnregisterEventHotKey(ref)
        self._hotkeys = []
        self._callbacks = {}
