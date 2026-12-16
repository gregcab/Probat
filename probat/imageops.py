"""Pure image operations used by the annotator (no GUI, unit-testable)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageFilter, ImageFont

COLORS = {
    "Rouge": (229, 57, 53),
    "Jaune": (255, 214, 0),
    "Vert": (67, 160, 71),
    "Bleu": (30, 136, 229),
    "Noir": (0, 0, 0),
}


def norm_box(x0: float, y0: float, x1: float, y1: float) -> tuple[int, int, int, int]:
    """Order the corners of a dragged rectangle and round to ints."""
    left, right = sorted((int(round(x0)), int(round(x1))))
    top, bottom = sorted((int(round(y0)), int(round(y1))))
    return left, top, right, bottom


def clamp_box(box, size) -> tuple[int, int, int, int] | None:
    w, h = size
    left, top, right, bottom = box
    left, top = max(0, left), max(0, top)
    right, bottom = min(w, right), min(h, bottom)
    if right - left < 1 or bottom - top < 1:
        return None
    return left, top, right, bottom


def load_font(size: int):
    for name in ("arialbd.ttf", "arial.ttf", "segoeui.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


@dataclass
class Op:
    kind: str  # rect, arrow, highlight, text, blur, mask
    box: tuple[int, int, int, int]  # for arrow: (x0, y0, x1, y1) not normalised
    color: tuple[int, int, int] = COLORS["Rouge"]
    width: int = 4
    text: str = ""
    extra: dict = field(default_factory=dict)


def pixelate_region(img: Image.Image, box, block: int | None = None) -> None:
    """Irreversibly redact a region: pixelate then blur it, in place."""
    box = clamp_box(box, img.size)
    if box is None:
        return
    region = img.crop(box)
    w, h = region.size
    if block is None:
        block = max(8, min(w, h) // 6)
    small = region.resize((max(1, w // block), max(1, h // block)), Image.Resampling.BILINEAR)
    region = small.resize((w, h), Image.Resampling.NEAREST)
    region = region.filter(ImageFilter.GaussianBlur(radius=max(2, block // 3)))
    img.paste(region, box[:2])


def draw_arrow(draw: ImageDraw.ImageDraw, x0, y0, x1, y1, color, width) -> None:
    angle = math.atan2(y1 - y0, x1 - x0)
    head = max(12, width * 4)
    # Stop the shaft a bit before the tip so the head stays sharp.
    sx = x1 - math.cos(angle) * head * 0.6
    sy = y1 - math.sin(angle) * head * 0.6
    draw.line((x0, y0, sx, sy), fill=color, width=width)
    left = (x1 - head * math.cos(angle - math.pi / 7), y1 - head * math.sin(angle - math.pi / 7))
    right = (x1 - head * math.cos(angle + math.pi / 7), y1 - head * math.sin(angle + math.pi / 7))
    draw.polygon([(x1, y1), left, right], fill=color)


def apply_op(img: Image.Image, op: Op) -> Image.Image:
    """Apply one operation and return the resulting image (may be the same object)."""
    if op.kind in ("blur", "mask"):
        box = clamp_box(norm_box(*op.box), img.size)
        if box:
            if op.kind == "blur":
                pixelate_region(img, box)
            else:
                ImageDraw.Draw(img).rectangle(box, fill=op.color)
        return img
    if op.kind == "highlight":
        box = clamp_box(norm_box(*op.box), img.size)
        if box:
            overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
            ImageDraw.Draw(overlay).rectangle(box, fill=(*op.color, 90))
            img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        return img
    draw = ImageDraw.Draw(img)
    if op.kind == "rect":
        draw.rectangle(norm_box(*op.box), outline=op.color, width=op.width)
    elif op.kind == "arrow":
        draw_arrow(draw, *op.box, op.color, op.width)
    elif op.kind == "text" and op.text:
        size = op.extra.get("size", 22)
        font = load_font(size)
        x, y = op.box[:2]
        # White halo so the text stays readable on any background.
        draw.text((x, y), op.text, fill=op.color, font=font,
                  stroke_width=max(2, size // 10), stroke_fill=(255, 255, 255))
    return img


def render(base: Image.Image, ops: list[Op]) -> Image.Image:
    img = base.convert("RGB").copy()
    for op in ops:
        img = apply_op(img, op)
    return img
