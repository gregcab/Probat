import pytest
from PIL import Image

from probat import capture, winapi
from probat.hotkeys import HotkeyError, parse_hotkey
from probat.imageops import COLORS, Op, norm_box, render


def _pattern(size=(200, 100)):
    img = Image.new("RGB", size, "white")
    for x in range(0, size[0], 2):  # high-frequency stripes, like text
        for y in range(size[1]):
            img.putpixel((x, y), (0, 0, 0))
    return img


def test_norm_box():
    assert norm_box(50, 40, 10, 5) == (10, 5, 50, 40)


def test_blur_changes_only_the_zone():
    base = _pattern()
    out = render(base, [Op("blur", (120, 60, 20, 10))])  # reversed drag
    assert out.size == base.size
    inside = out.crop((30, 20, 110, 50))
    original_inside = base.crop((30, 20, 110, 50))
    assert inside.tobytes() != original_inside.tobytes()
    # stripes are destroyed: low contrast inside
    lo, hi = inside.convert("L").getextrema()
    assert hi - lo < 120
    # outside untouched
    assert out.crop((150, 0, 200, 100)).tobytes() == base.crop((150, 0, 200, 100)).tobytes()
    assert base.getpixel((40, 30)) in ((0, 0, 0), (255, 255, 255))  # base not mutated


def test_mask_rect_arrow_text_highlight():
    base = Image.new("RGB", (300, 200), "white")
    ops = [
        Op("mask", (10, 10, 50, 50), COLORS["Noir"]),
        Op("rect", (60, 10, 120, 60), COLORS["Rouge"], 3),
        Op("arrow", (150, 150, 250, 50), COLORS["Bleu"], 4),
        Op("highlight", (10, 120, 100, 180), COLORS["Jaune"]),
        Op("text", (130, 170, 0, 0), COLORS["Rouge"], text="Error here", extra={"size": 18}),
        Op("blur", (-50, -50, 5000, 5000)),  # out of bounds is clamped, not an error
    ]
    out = render(base, ops[:-1])
    assert out.getpixel((30, 30)) == (0, 0, 0)
    assert out.getpixel((60, 30)) == COLORS["Rouge"]
    assert out.getpixel((250, 50)) != (255, 255, 255)
    r, g, b = out.getpixel((50, 150))
    assert r > 200 and g > 200 and b < 230  # yellow tint
    assert render(base, ops).size == base.size


def test_crop_screen_rect_with_negative_origin():
    desktop = Image.new("RGB", (3840, 1080))
    desktop.paste((255, 0, 0), (1920, 0, 3840, 1080))
    # left monitor at x=-1920 → primary monitor (red) at x 0..1920
    crop = capture.crop_screen_rect(desktop, (-1920, 0), (100, 100, 300, 200))
    assert crop.size == (200, 100) and crop.getpixel((0, 0)) == (255, 0, 0)
    # partially off-screen window is clamped
    crop = capture.crop_screen_rect(desktop, (-1920, 0), (1800, -20, 2100, 100))
    assert crop.size == (120, 100)
    with pytest.raises(ValueError):
        capture.crop_screen_rect(desktop, (0, 0), (5000, 0, 6000, 10))


def test_capture_active_window(monkeypatch):
    from probat import macapi
    monkeypatch.setattr(macapi, "IS_MAC", False)  # exercise the Windows/Linux code path
    desktop = Image.new("RGB", (800, 600), "blue")
    monkeypatch.setattr(capture, "grab_desktop", lambda: (desktop, (0, 0)))
    monkeypatch.setattr(winapi, "get_foreground_window",
                        lambda: winapi.WindowInfo(1, "Notepad", 10, 20, 410, 320))
    cap = capture.capture_active_window()
    assert cap.mode == "window" and cap.window_title == "Notepad" and cap.image.size == (400, 300)
    monkeypatch.setattr(winapi, "get_foreground_window", lambda: None)
    cap = capture.capture_active_window()
    assert cap.mode == "screen" and cap.image.size == (800, 600)


@pytest.mark.parametrize("text,expected", [
    ("Ctrl+Shift+A", (winapi.MOD_CONTROL | winapi.MOD_SHIFT, ord("A"))),
    ("alt + f9", (winapi.MOD_ALT, 0x78)),
    ("Ctrl+Alt+PrintScreen", (winapi.MOD_CONTROL | winapi.MOD_ALT, 0x2C)),
    ("F8", (0, 0x77)),
    ("Win+Shift+1", (winapi.MOD_WIN | winapi.MOD_SHIFT, ord("1"))),
    ("Ctrl+Maj+A", (winapi.MOD_CONTROL | winapi.MOD_SHIFT, ord("A"))),
    ("Ctrl+Alt+Impr", (winapi.MOD_CONTROL | winapi.MOD_ALT, 0x2C)),
])
def test_parse_hotkey(text, expected):
    assert parse_hotkey(text) == expected


@pytest.mark.parametrize("text", ["", "Ctrl+Shift", "A", "Ctrl+A+B", "Ctrl+Banana"])
def test_parse_hotkey_errors(text):
    with pytest.raises(HotkeyError):
        parse_hotkey(text)


def test_settings_roundtrip(tmp_path):
    from probat.settings import Settings, _default_hotkey
    p = tmp_path / "s.json"
    s = Settings(tester="Bob", hotkey_area="Alt+F9")
    s.save(p)
    p.write_text(p.read_text().replace("{", '{"unknown_key": 1,', 1))
    loaded = Settings.load(p)
    assert loaded.tester == "Bob" and loaded.hotkey_area == "Alt+F9"
    assert Settings.load(tmp_path / "missing.json").hotkey_window == _default_hotkey("W")
