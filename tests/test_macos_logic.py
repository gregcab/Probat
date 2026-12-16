"""macOS logic that does not need a Mac: hotkey parsing, key maps, multi-display stitching."""
import pytest
from PIL import Image

from probat.hotkeys import HotkeyError, format_hotkey, split_hotkey
from probat.hotkeys_mac import ANSI_KEYCODES, CMD_KEY, CONTROL_KEY, OPTION_KEY, SHIFT_KEY, mac_hotkey
from probat.macapi import DisplayRect, pick_front_window, stitch_displays
from probat.settings import _default_hotkey


@pytest.mark.parametrize("text,mods,key", [
    ("Ctrl+Option+A", {"ctrl", "alt"}, "A"),
    ("Cmd+Maj+F5", {"cmd", "shift"}, "F5"),
    ("⌃⌥W", {"ctrl", "alt"}, "W"),
    ("⌘⇧ 1", {"cmd", "shift"}, "1"),
    ("ctrl-alt-espace", {"ctrl", "alt"}, "SPACE"),
])
def test_split_hotkey(text, mods, key):
    assert split_hotkey(text) == (frozenset(mods), key)


def test_format_hotkey_mac_symbols():
    assert format_hotkey("Ctrl+Option+A", mac=True) == "⌃⌥A"
    assert format_hotkey("Maj+Cmd+Ctrl+F9", mac=True) == "⌃⇧⌘F9"
    assert format_hotkey("Ctrl+Maj+A", mac=False) == "Ctrl+Maj+A"
    assert format_hotkey("nonsense+", mac=True) == "nonsense+"


def test_mac_hotkey_qwerty_and_azerty():
    assert mac_hotkey("Ctrl+Option+A") == (CONTROL_KEY | OPTION_KEY, ANSI_KEYCODES["A"])
    assert mac_hotkey("Cmd+Maj+F1") == (CMD_KEY | SHIFT_KEY, 0x7A)
    # On AZERTY the "A" key sits where QWERTY has "Q": the layout table must win.
    azerty = {"A": ANSI_KEYCODES["Q"], "Q": ANSI_KEYCODES["A"], "W": ANSI_KEYCODES["Z"]}
    assert mac_hotkey("Ctrl+Option+A", azerty)[1] == ANSI_KEYCODES["Q"]
    assert mac_hotkey("Ctrl+Option+W", azerty)[1] == ANSI_KEYCODES["Z"]
    # characters missing from the layout table (digits on AZERTY) fall back to positions
    assert mac_hotkey("Ctrl+Option+1", azerty)[1] == ANSI_KEYCODES["1"]
    with pytest.raises(HotkeyError):
        mac_hotkey("Ctrl+Option+PrintScreen")


def test_default_hotkeys_per_platform():
    assert _default_hotkey("A", "darwin") == "Ctrl+Option+A"
    assert _default_hotkey("A", "win32") == "Ctrl+Maj+A"


def test_stitch_retina_and_normal_display():
    # Retina main display 1440x900 pt (2880x1800 px), plus a 1920x1080 external screen
    # on its left, slightly higher.
    main = Image.new("RGB", (2880, 1800), "red")
    ext = Image.new("RGB", (1920, 1080), "blue")
    out = stitch_displays([(main, DisplayRect(0, 0, 1440, 900)),
                           (ext, DisplayRect(-1920, -100, 1920, 1080))])
    # canvas in Retina pixels: width (1920+1440)*2, height from -100 to 980 => 1080*2
    assert out.size == (6720, 2160)
    assert out.getpixel((10, 10)) == (0, 0, 255)          # external screen
    assert out.getpixel((3840 + 10, 200 + 10)) == (255, 0, 0)  # main screen at x=1920pt, y=100pt
    assert out.getpixel((3840 + 10, 5)) == (0, 0, 0)      # gap above the main screen


def test_stitch_single_display_is_untouched():
    img = Image.new("RGB", (100, 50), "green")
    assert stitch_displays([(img, DisplayRect(0, 0, 50, 25))]).size == (100, 50)
    with pytest.raises(ValueError):
        stitch_displays([])


def test_pick_front_window():
    windows = [
        {"id": 1, "pid": 10, "layer": 25, "width": 400, "height": 30},   # menu bar item
        {"id": 2, "pid": 99, "layer": 0, "width": 800, "height": 600},   # Probat itself
        {"id": 3, "pid": 11, "layer": 0, "width": 20, "height": 20},     # tiny helper
        {"id": 4, "pid": 12, "layer": 0, "width": 800, "height": 600, "alpha": 0.0},
        {"id": 5, "pid": 13, "layer": 0, "width": 1200, "height": 800},  # the real target
        {"id": 6, "pid": 14, "layer": 0, "width": 1200, "height": 800},
    ]
    assert pick_front_window(windows, own_pid=99)["id"] == 5
    assert pick_front_window(windows[:4], own_pid=99) is None
