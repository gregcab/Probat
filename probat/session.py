"""A test session: metadata plus an ordered list of captured steps, saved on disk.

Folder layout::

    <output>/2026-12-16_TC-042_Login/
        session.json
        step_20261216_101530_123456.png
        ...
"""
from __future__ import annotations

import json
import re
import uuid
from dataclasses import asdict, dataclass, field, fields
from datetime import datetime
from pathlib import Path

from PIL import Image

STATUSES = ("Pass", "Fail", "Blocked", "Info")  # internal keys, stored in session.json
# Labels shown to the user (the stored keys stay in English so old sessions keep working).
STATUS_LABELS = {
    "Pass": "Réussi",
    "Fail": "Échec",
    "Blocked": "Bloqué",
    "Info": "Info",
    "Not run": "Non exécuté",
}


def status_label(status: str) -> str:
    return STATUS_LABELS.get(status, status)
SESSION_FILE = "session.json"


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def safe_name(text: str, fallback: str = "session") -> str:
    text = re.sub(r"[^\w\-. ]+", "_", text, flags=re.UNICODE).strip(" ._")
    text = re.sub(r"[\s_]+", "_", text).strip("_")
    return text[:60] or fallback


@dataclass
class Step:
    image: str  # file name relative to the session folder
    timestamp: str = field(default_factory=_now)
    window_title: str = ""
    mode: str = "area"
    caption: str = ""
    status: str = "Info"
    comment: str = ""
    original: str = ""  # optional un-annotated copy
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])


@dataclass
class TestSession:
    __test__ = False  # not a pytest test class

    project: str = ""
    test_case_id: str = ""
    test_title: str = ""
    tester: str = ""
    environment: str = ""
    version: str = ""
    description: str = ""
    created: str = field(default_factory=_now)
    steps: list[Step] = field(default_factory=list)
    folder: Path | None = field(default=None, compare=False, repr=False)

    # ----- result -------------------------------------------------------
    @property
    def overall_status(self) -> str:
        statuses = {s.status for s in self.steps}
        if not self.steps:
            return "Not run"
        if "Fail" in statuses:
            return "Fail"
        if "Blocked" in statuses:
            return "Blocked"
        if "Pass" in statuses:
            return "Pass"
        return "Info"

    # ----- disk -----------------------------------------------------------
    def default_folder_name(self) -> str:
        date = self.created[:10]
        label = "_".join(p for p in (self.test_case_id, self.test_title) if p) or "session"
        return f"{date}_{safe_name(label)}"

    def ensure_folder(self, output_dir: Path | str) -> Path:
        if self.folder is None:
            base = Path(output_dir)
            folder = base / self.default_folder_name()
            n = 2
            while folder.exists() and any(folder.iterdir()):
                folder = base / f"{self.default_folder_name()}_{n}"
                n += 1
            self.folder = folder
        self.folder.mkdir(parents=True, exist_ok=True)
        return self.folder

    def image_path(self, step: Step) -> Path:
        assert self.folder is not None
        return self.folder / step.image

    def add_capture(self, image: Image.Image, output_dir: Path | str, *, mode: str = "area",
                    window_title: str = "", caption: str = "", status: str = "Info") -> Step:
        folder = self.ensure_folder(output_dir)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        name = f"step_{stamp}.png"
        image.save(folder / name, "PNG", optimize=True)
        step = Step(image=name, window_title=window_title, mode=mode,
                    caption=caption or window_title, status=status)
        self.steps.append(step)
        self.save()
        return step

    def replace_image(self, step: Step, image: Image.Image, keep_original: bool = False) -> None:
        path = self.image_path(step)
        if keep_original and not step.original:
            orig_name = path.stem + ".orig.png"
            path.replace(path.with_name(orig_name))
            step.original = orig_name
        image.save(path, "PNG", optimize=True)
        self.save()

    def remove_step(self, step: Step) -> None:
        self.steps.remove(step)
        for name in (step.image, step.original):
            if name and self.folder:
                try:
                    (self.folder / name).unlink()
                except OSError:
                    pass
        self.save()

    def move_step(self, step: Step, delta: int) -> None:
        i = self.steps.index(step)
        j = max(0, min(len(self.steps) - 1, i + delta))
        if i != j:
            self.steps.insert(j, self.steps.pop(i))
            self.save()

    def to_dict(self) -> dict:
        data = asdict(self)
        data.pop("folder", None)
        return data

    def save(self) -> None:
        if self.folder is None:
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        tmp = self.folder / (SESSION_FILE + ".tmp")
        tmp.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.folder / SESSION_FILE)

    @classmethod
    def load(cls, folder: Path | str) -> "TestSession":
        folder = Path(folder)
        if folder.is_file():
            folder = folder.parent
        data = json.loads((folder / SESSION_FILE).read_text(encoding="utf-8"))
        step_fields = {f.name for f in fields(Step)}
        steps = [Step(**{k: v for k, v in s.items() if k in step_fields}) for s in data.pop("steps", [])]
        known = {f.name for f in fields(cls)} - {"steps", "folder"}
        session = cls(**{k: v for k, v in data.items() if k in known})
        session.steps = steps
        session.folder = folder
        return session
