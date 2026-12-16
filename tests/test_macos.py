"""Checks that only make sense on a real Mac (run in CI on macos-latest)."""
import sys

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="macOS only")


def test_window_list_and_displays():
    from probat import macapi
    windows = macapi.list_windows()
    assert isinstance(windows, list)
    for w in windows:
        assert {"id", "pid", "layer", "width", "height"} <= set(w)
    assert macapi.displays(), "at least one display expected"
    macapi.frontmost_window()  # must not crash, may be None on a headless runner


def test_keyboard_layout_table():
    from probat.hotkeys_mac import current_layout_keymap
    keymap = current_layout_keymap()
    # The CI runner uses a US layout: A is key code 0.
    assert keymap.get("A") == 0


def test_register_and_release_hotkey():
    from probat.hotkeys_mac import MacHotkeys
    mgr = MacHotkeys()
    errors = mgr.start({"Ctrl+Option+Cmd+F19": lambda: None})
    mgr.stop()
    assert errors == []


def test_full_screen_capture():
    from probat import macapi
    if not macapi.has_screen_access():
        pytest.skip("Screen Recording permission not granted on this runner")
    img = macapi.capture_all_displays()
    assert img.width > 0 and img.height > 0
