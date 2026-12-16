"""Checks that only make sense on a real Windows desktop (run in CI on windows-latest)."""
import sys

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows only")


def test_grab_desktop():
    from probat import capture, winapi
    winapi.set_dpi_aware()
    img, origin = capture.grab_desktop()
    assert img.width > 0 and img.height > 0
    assert isinstance(origin[0], int)


def test_foreground_window_does_not_crash():
    from probat import winapi
    info = winapi.get_foreground_window()
    assert info is None or info.width > 0


def test_register_and_release_hotkey():
    from probat.hotkeys import HotkeyManager
    mgr = HotkeyManager()
    errors = mgr.start({"Ctrl+Alt+Shift+F11": lambda: None})
    mgr.stop()
    assert errors == []
