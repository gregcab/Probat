"""User preferences, stored per user (no admin rights needed)."""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path


def config_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "Probat"


def default_output_dir() -> Path:
    docs = Path.home() / "Documents"
    return (docs if docs.is_dir() else Path.home()) / "Probat"


def _default_hotkey(key: str, platform: str | None = None) -> str:
    platform = platform or sys.platform
    return f"Ctrl+Option+{key}" if platform == "darwin" else f"Ctrl+Maj+{key}"


@dataclass
class Settings:
    tester: str = ""
    output_dir: str = field(default_factory=lambda: str(default_output_dir()))
    # On a Mac, Ctrl+Option avoids clashing with the system (⌘⇧3/4/5) and app (⌘⇧…) shortcuts.
    hotkey_area: str = field(default_factory=lambda: _default_hotkey("A"))
    hotkey_window: str = field(default_factory=lambda: _default_hotkey("W"))
    hotkey_screen: str = field(default_factory=lambda: _default_hotkey("F"))
    button_delay: int = 2  # seconds before capturing when a button is used
    annotate_after_capture: bool = False
    keep_original: bool = False  # keep un-annotated copy (off: redacted data is not retained)
    open_report_after_export: bool = True

    @classmethod
    def load(cls, path: Path | None = None) -> "Settings":
        path = path or config_dir() / "settings.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})

    def save(self, path: Path | None = None) -> None:
        path = path or config_dir() / "settings.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
