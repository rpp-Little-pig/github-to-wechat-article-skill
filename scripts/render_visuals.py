#!/usr/bin/env python3
"""Render deterministic 4K Baoyu-style visuals from visuals.json."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


S = 2
BODY_SIZE = (3840, 2160)
COVER_SIZE = (3600, 1532)
PAPER = "#F7F3EC"
WHITE = "#FFFFFF"
INK = "#172033"
BODY = "#34445A"
DECK = "#4B5D74"
MUTED = "#8793A4"
PURPLE = "#5B43D6"
LAVENDER = "#F1EDFF"
BLUE = "#2D6CE7"
ORANGE = "#F28A2B"
RED = "#D85A66"


def sc(value: float) -> int:
    return int(round(value * S))


def box(values) -> tuple[int, int, int, int]:
    return tuple(sc(value) for value in values)


def color(value: str, alpha: int = 255) -> tuple[int, int, int, int]:
    raw = value.lstrip("#")
    return tuple(int(raw[index : index + 2], 16) for index in (0, 2, 4)) + (alpha,)


def find_font(bold: bool, explicit: str | None = None) -> str:
    candidates = [explicit] if explicit else []
    if bold:
        candidates += [
            r"C:\Windows\Fonts\Noto Sans SC Bold (TrueType).otf",
            r"C:\Windows\Fonts\msyhbd.ttc",
            "/System/Library/Fonts/PingFang.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        ]
    else:
        candidates += [
            r"C:\Windows\Fonts\Noto Sans SC (TrueType).otf",
            r"C:\Windows\Fonts\msyh.ttc",
            "/System/Library/Fonts/PingFang.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    raise FileNotFoundError("No Chinese font found. Set font_regular/font_bold in visuals.json.")


class Style:
    def __init__(self, spec: dict):
        self.regular_path = find_font(False, spec.get("font_regular"))
        self.bold_path = find_font(True, spec.get("font_bold"))

    def font(self, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
        return ImageFont.truetype(self.bold_path if bold else self.regular_path, sc(size))


def paper_canvas(size=BODY_SIZE) -> Image.Image:
    image = Image.new("RGBA", size, color(PAPER))
    draw = ImageDraw.Draw(image)
    for y in range(0, size[1], sc(14)):
        draw.line((0, y, size[0], y), fill=color("#F0ECE4"), width=max(1, S))
    return image


def rounded(draw: ImageDraw.ImageDraw, values, fill, radius=24, outline=None, width=1):
    draw.rounded_rectangle(box(values), radius=sc(radius), fill=color(fill) if isinstance(fill, str) else fill, outline=color(outline) if isinstance(outline, str) else outline, width=sc(width))


def shadow_card(image: Image.Image, values, fill=WHITE, radius=26, alpha=22, offset=12):
    x1, y1, x2, y2 = box(values)
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    draw.rounded_rectangle((x1, y1 + sc(offset), x2, y2 + sc(offset)), radius=sc(radius), fill=(23, 32, 51, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(sc(16)))
    image.alpha_composite(layer)
    ImageDraw.Draw(image).rounded_rectangle((x1, y1, x2, y2), radius=sc(radius), fill=color(fill))


def text(draw: ImageDraw.ImageDraw, xy, value: str, style: Style, size: int, fill=INK, bold=False):
    draw.text((sc(xy[0]), sc(xy[1])), str(value), font=style.font(size, bold), fill=color(fill))


def label(draw: ImageDraw.ImageDraw, xy, value: str, style: Style, size=28):
    font = style.font(size, True)
    bounds = draw.textbbox((0, 0), value, font=font)
    width = bounds[2] - bounds[0]
    x, y = sc(xy[0]), sc(xy[1])
    draw.rounded_rectangle((x, y, x + width + sc(34), y + sc(size + 24)), radius=sc(18), fill=color(LAVENDER))
    draw.text((x + sc(17), y + sc(8)), value, font=font, fill=color(PURPLE))


def wrap_text(draw: ImageDraw.ImageDraw, value: str, style: Style, size: int, max_width: int, bold=False) -> list[str]:
    font = style.font(size, bold)
    lines: list[str] = []
    line = ""
    for char in str(value):
        if char == "\n":
            lines.append(line)
            line = ""
            continue
        trial = line + char
        if not line or draw.textbbox((0, 0), trial, font=font)[2] <= sc(max_width):
            line = trial
        else:
            lines.append(line)
            line = char
    if line:
        lines.append(line)
    return lines


def multiline(draw: ImageDraw.ImageDraw, xy, value: str, style: Style, size: int, max_width: int, fill=INK, bold=False, line_height=1.35):
    y = xy[1]
    for line in wrap_text(draw, value, style, size, max_width, bold):
        text(draw, (xy[0], y), line, style, size, fill, bold)
        y += size * line_height


def header(image: Image.Image, visual: dict, style: Style):
    draw = ImageDraw.Draw(image)
    label(draw, (110, 64), visual.get("eyebrow", "重点拆解"), style)
    text(draw, (110, 126), visual["title"], style, 58, INK, True)
    if visual.get("subtitle"):
        text(draw, (110, 212), visual["subtitle"], style, 29, DECK)


def render_cover(visual: dict, style: Style) -> Image.Image:
    image = paper_canvas(COVER_SIZE)
    draw = ImageDraw.Draw(image)
    label(draw, (92, 70), visual.get("eyebrow", "开源 AGENT SKILL"), style, 25)
    lines = visual.get("title_lines") or [visual.get("title", "把项目做成"), "公众号完整教程"]
    text(draw, (92, 164), lines[0], style, 76, INK, True)
    text(draw, (92, 258), lines[1] if len(lines) > 1 else "", style, 76, PURPLE, True)
    draw.rounded_rectangle(box((94, 378, 826, 382)), radius=sc(2), fill=color(PURPLE))
    text(draw, (92, 416), visual.get("metrics", "高清配图  ·  小白教程  ·  一键复制 HTML"), style, 29, DECK, True)
    text(draw, (92, 483), visual.get("subtitle", "官方核验，不夸大项目能力"), style, 25, MUTED)
    text(draw, (92, 662), visual.get("footer", "GitHub OPEN SOURCE"), style, 22, INK, True)

    cards = visual.get("cards", ["README", "TUTORIAL", "HTML"])
    for index, card in enumerate(cards[:3]):
        x = 878 + index * 80
        y = 160 + index * 26
        fill = ["#E5E0D8", "#D8D0F8", "#BFB3F3"][index]
        rounded(draw, (x, y, x + 350, y + 390), fill, 15, WHITE, 3)
        text(draw, (x + 25, y + 22), card, style, 18, INK if index == 0 else PURPLE, True)
        for row in range(5):
            rounded(draw, (x + 26, y + 84 + row * 45, x + 250 + (row % 2) * 46, y + 93 + row * 45), WHITE, 4)

    stage = (1115, 124, 1725, 603)
    shadow_card(image, stage, WHITE, 20, 34, 16)
    draw = ImageDraw.Draw(image)
    rounded(draw, (1134, 143, 1706, 575), INK, 13)
    for x in range(1160, 1700, 48):
        draw.line((sc(x), sc(174), sc(x), sc(530)), fill=color(PURPLE, 70), width=S)
    for y in range(174, 530, 48):
        draw.line((sc(1160), sc(y), sc(1680), sc(y)), fill=color(PURPLE, 70), width=S)
    text(draw, (1180, 183), visual.get("stage_label", "STEP 07 / 12"), style, 17, "#A89CF3", True)
    stage_lines = visual.get("stage_lines", ["ONE STEP", "ONE IDEA"])
    text(draw, (1180, 260), stage_lines[0], style, 49, WHITE, True)
    text(draw, (1180, 324), stage_lines[1], style, 49, "#B7A8FF", True)
    draw.ellipse(box((1456, 235, 1648, 425)), fill=color(PURPLE))
    draw.polygon([(sc(1528), sc(283)), (sc(1528), sc(375)), (sc(1603), sc(329))], fill=color(WHITE))
    rounded(draw, (1180, 492, 1650, 499), "#3F4A61", 3)
    rounded(draw, (1180, 492, 1470, 499), PURPLE, 3)
    return image


def render_comparison(visual: dict, style: Style) -> Image.Image:
    image = paper_canvas()
    header(image, visual, style)
    left, right = (110, 330, 915, 960), (1005, 330, 1810, 960)
    shadow_card(image, left, "#FFF7F5")
    shadow_card(image, right, "#F4F1FF")
    draw = ImageDraw.Draw(image)
    text(draw, (160, 380), visual.get("left_title", "它不是"), style, 37, RED, True)
    text(draw, (1055, 380), visual.get("right_title", "它其实是"), style, 37, PURPLE, True)
    for side, items, start_x, tone in [
        ("left", visual.get("left_items", []), 160, RED),
        ("right", visual.get("right_items", []), 1055, PURPLE),
    ]:
        for index, item in enumerate(items[:4]):
            y = 490 + index * 115
            draw.ellipse(box((start_x, y + 6, start_x + 44, y + 50)), fill=color("#FFE0E0" if side == "left" else "#DDD5FF"))
            mark = "×" if side == "left" else "✓"
            text(draw, (start_x + 9, y + 4), mark, style, 24, tone, True)
            multiline(draw, (start_x + 72, y), item, style, 29, 620, BODY, True)
    return image


def render_pipeline(visual: dict, style: Style) -> Image.Image:
    image = paper_canvas()
    header(image, visual, style)
    stages = visual.get("stages", [])[:5]
    if len(stages) < 2:
        raise ValueError("pipeline requires at least 2 stages")
    draw = ImageDraw.Draw(image)
    available = 1700
    gap = 45
    card_width = (available - gap * (len(stages) - 1)) / len(stages)
    for index, stage in enumerate(stages):
        x = 110 + index * (card_width + gap)
        shadow_card(image, (x, 390, x + card_width, 790), WHITE, 24)
        draw = ImageDraw.Draw(image)
        text(draw, (x + 28, 418), f"{index + 1:02d}", style, 24, PURPLE, True)
        text(draw, (x + 28, 476), stage.get("kicker", "STAGE"), style, 20, MUTED, True)
        multiline(draw, (x + 28, 548), stage["title"], style, 34, int(card_width - 54), INK, True)
        multiline(draw, (x + 28, 660), stage.get("subtitle", ""), style, 24, int(card_width - 54), DECK)
        if index < len(stages) - 1:
            text(draw, (x + card_width + 8, 560), "→", style, 38, PURPLE, True)
    if visual.get("note"):
        rounded(draw, (250, 860, 1670, 970), LAVENDER, 22)
        multiline(draw, (295, 885), visual["note"], style, 30, 1320, PURPLE, True)
    return image


def render_grid(visual: dict, style: Style) -> Image.Image:
    image = paper_canvas()
    header(image, visual, style)
    cards = visual.get("cards", [])[:6]
    if not cards:
        raise ValueError("grid requires cards")
    for index, card in enumerate(cards):
        col, row = index % 3, index // 3
        x, y = 110 + col * 580, 340 + row * 300
        shadow_card(image, (x, y, x + 520, y + 220), WHITE, 22)
        draw = ImageDraw.Draw(image)
        text(draw, (x + 28, y + 24), f"{index + 1:02d}", style, 26, PURPLE, True)
        text(draw, (x + 28, y + 72), card["title"], style, 36, INK, True)
        multiline(draw, (x + 28, y + 132), card.get("subtitle", ""), style, 24, 450, DECK)
    return image


def render_terminal(visual: dict, style: Style) -> Image.Image:
    image = paper_canvas()
    header(image, visual, style)
    shadow_card(image, (110, 320, 1810, 650), INK, 24, 35)
    draw = ImageDraw.Draw(image)
    for index, tone in enumerate(["#FF6B6B", "#FFD166", "#48C78E"]):
        draw.ellipse(box((150 + index * 34, 355, 170 + index * 34, 375)), fill=color(tone))
    command = visual.get("command", "npx skills add owner/repo -s skill-name")
    multiline(draw, (150, 430), command, style, 30, 1550, WHITE, True, 1.55)
    steps = visual.get("steps", [])[:3]
    for index, step in enumerate(steps):
        x = 110 + index * 580
        shadow_card(image, (x, 730, x + 520, 950), WHITE, 22)
        draw = ImageDraw.Draw(image)
        draw.ellipse(box((x + 28, 768, x + 86, 826)), fill=color(PURPLE))
        text(draw, (x + 48, 773), str(index + 1), style, 25, WHITE, True)
        text(draw, (x + 112, 760), step["title"], style, 30, INK, True)
        multiline(draw, (x + 112, 820), step.get("subtitle", ""), style, 23, 370, DECK)
    if visual.get("note"):
        rounded(draw, (110, 990, 1810, 1050), "#FFF0DA", 16)
        text(draw, (144, 1001), visual["note"], style, 22, "#8A520B", True)
    return image


def render_split(visual: dict, style: Style) -> Image.Image:
    image = paper_canvas()
    header(image, visual, style)
    sides = [(visual.get("left", {}), (110, 330, 915, 930), WHITE, INK), (visual.get("right", {}), (1005, 330, 1810, 930), "#F4F1FF", PURPLE)]
    for data, values, fill, accent in sides:
        shadow_card(image, values, fill, 26)
        draw = ImageDraw.Draw(image)
        x1, y1, _, _ = values
        label(draw, (x1 + 50, y1 + 50), data.get("eyebrow", "路径"), style, 22)
        text(draw, (x1 + 50, y1 + 125), data.get("title", "模式"), style, 44, accent, True)
        for index, item in enumerate(data.get("items", [])[:4]):
            y = y1 + 250 + index * 100
            draw.ellipse(box((x1 + 50, y, x1 + 90, y + 40)), fill=color("#E7EBF0" if accent == INK else "#DDD5FF"))
            text(draw, (x1 + 65, y + 3), str(index + 1), style, 18, accent, True)
            multiline(draw, (x1 + 115, y - 4), item, style, 27, 620, BODY, True)
    return image


def render_gallery(visual: dict, style: Style, base_dir: Path) -> Image.Image:
    image = paper_canvas()
    header(image, visual, style)
    cards = visual.get("cards", [])[:4]
    for index, card in enumerate(cards):
        col, row = index % 2, index // 2
        x, y = 110 + col * 860, 300 + row * 360
        shadow_card(image, (x, y, x + 820, y + 330), WHITE, 20, 18, 9)
        source = Image.open((base_dir / card["image"]).resolve()).convert("RGB")
        source.thumbnail((sc(440), sc(248)), Image.Resampling.LANCZOS)
        image.paste(source, (sc(x + 18), sc(y + 18)))
        draw = ImageDraw.Draw(image)
        text(draw, (x + 485, y + 42), card["title"], style, 23, PURPLE, True)
        multiline(draw, (x + 485, y + 105), card.get("subtitle", ""), style, 29, 300, BODY, True)
    return image


RENDERERS = {
    "cover": render_cover,
    "comparison": render_comparison,
    "pipeline": render_pipeline,
    "grid": render_grid,
    "terminal": render_terminal,
    "split": render_split,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    args = parser.parse_args()

    spec_path = args.spec.resolve()
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    style = Style(spec)
    output_dir = args.out_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for visual in spec.get("visuals", []):
        kind = visual.get("type")
        if kind == "gallery":
            image = render_gallery(visual, style, spec_path.parent)
        elif kind in RENDERERS:
            image = RENDERERS[kind](visual, style)
        else:
            raise ValueError(f"Unsupported visual type: {kind!r}")
        filename = visual.get("filename") or f"{len(written):02d}-{kind}.png"
        target = output_dir / filename
        image.convert("RGB").save(target, format="PNG", optimize=True, compress_level=7)
        written.append(str(target))
    print(json.dumps({"count": len(written), "files": written}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
