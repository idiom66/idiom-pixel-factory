"""把作品导出为 PNG、GIF、精灵图集（带 JSON）和角色展示卡。全部本地生成。"""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
import re

from PIL import Image, ImageDraw, ImageFont

from .. import APP_NAME, __version__
from .generator import SPECIES_BY_ID
from .imaging import frame_to_image
from .models import PixelDocument, PixelFrame
from .palettes import get_palette

INVALID_FILENAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def sanitize_filename(name: str, fallback: str = "idiom角色") -> str:
    cleaned = INVALID_FILENAME.sub("_", str(name)).strip().rstrip(".")
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned[:40] or fallback


def _prepare(path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def export_frame_png(frame: PixelFrame, path: Path | str, *, scale: int = 1) -> Path:
    """导出当前帧的透明背景 PNG；scale 为正整数时用最近邻放大。"""
    if not isinstance(scale, int) or scale < 1 or scale > 32:
        raise ValueError("放大倍数必须是 1 到 32 的整数")
    target = _prepare(Path(path))
    frame_to_image(frame, scale=scale).save(target, format="PNG")
    return target


def export_gif(frames: list[PixelFrame], fps: int, path: Path | str) -> Path:
    """导出循环 GIF 动画（透明背景）。帧数很多时 Pillow 也能处理，但这里限制在 256 帧内。"""
    if not frames:
        raise ValueError("没有可以导出的动画帧")
    if len(frames) > 256:
        raise ValueError("GIF 最多支持 256 帧，请减少帧数后再导出")
    if isinstance(fps, bool) or not isinstance(fps, int) or not 1 <= fps <= 24:
        raise ValueError("帧率必须在 1 到 24 之间")
    target = _prepare(Path(path))
    images = [frame_to_image(frame) for frame in frames]
    # GIF 的帧延迟以 10 毫秒为单位，按最近档位取整（例如 8 FPS → 120ms）。
    duration = max(20, int(round((1000 / fps) / 10)) * 10)
    images[0].save(
        target,
        format="GIF",
        save_all=True,
        append_images=images[1:],
        duration=[duration] * len(images),
        loop=0,
        disposal=2,
        transparency=0,
        optimize=False,
    )
    return target


def export_spritesheet(frames: list[PixelFrame], fps: int, path: Path | str, name: str = "") -> dict:
    """水平排布每帧生成精灵图集 PNG，并在旁边写入同名 JSON 动画元数据。"""
    if not frames:
        raise ValueError("没有可以导出的动画帧")
    if isinstance(fps, bool) or not isinstance(fps, int) or not 1 <= fps <= 24:
        raise ValueError("帧率必须在 1 到 24 之间")
    target = _prepare(Path(path))
    first = frames[0]
    width, height = first.width, first.height
    if any(frame.width != width or frame.height != height for frame in frames):
        raise ValueError("每一帧的尺寸必须相同")
    sheet = Image.new("RGBA", (width * len(frames), height), (0, 0, 0, 0))
    for index, frame in enumerate(frames):
        sheet.paste(frame_to_image(frame), (index * width, 0))
    sheet.save(target, format="PNG")
    frames_meta = []
    duration_ms = round(1000 / int(fps))
    for index in range(len(frames)):
        frames_meta.append(
            {
                "index": index,
                "x": index * width,
                "y": 0,
                "width": width,
                "height": height,
                "durationMs": duration_ms,
            }
        )
    meta = {
        "format": "idiom-pixel-factory-spritesheet",
        "version": 1,
        "name": name or target.stem,
        "image": target.name,
        "frameWidth": width,
        "frameHeight": height,
        "columns": len(frames),
        "rows": 1,
        "frameCount": len(frames),
        "fps": int(fps),
        "frames": frames_meta,
    }
    meta_path = target.with_suffix(".json")
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"sheet": target, "metadata": meta_path, **meta}


def _rgb(hex_color: str) -> tuple[int, int, int]:
    value = hex_color.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _mix(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(round(a + (b - a) * t) for a, b in zip(c1, c2))  # type: ignore[return-value]


def _rgba(color: tuple[int, int, int] | str, alpha: int = 255) -> tuple[int, int, int, int]:
    rgb = _rgb(color) if isinstance(color, str) else color
    return rgb[0], rgb[1], rgb[2], alpha


@lru_cache(maxsize=32)
def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _draw_text(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, font: ImageFont.ImageFont, fill: tuple, anchor: str = "la") -> None:
    draw.text(xy, text, font=font, fill=fill, anchor=anchor)


def _fit_font_size(text: str, max_width: int, start: int, minimum: int, bold: bool = True) -> int:
    for size in range(start, minimum - 1, -2):
        font = _font(size, bold)
        # textlength can return float in Pillow
        if font.getlength(text) <= max_width:
            return size
    return minimum


def export_character_card(document: PixelDocument, path: Path | str) -> Path:
    """生成一张 960×640 的角色档案卡，适合附在项目展示或简历作品集里。"""
    target = _prepare(Path(path))
    palette = get_palette(document.palette)
    species = SPECIES_BY_ID.get(document.species)
    species_name = species.name if species else document.species
    tagline = species.tagline if species else "从像素里诞生的小伙伴"
    width, height = 960, 640
    ink = _rgb(palette.ink)
    body = _rgb(palette.body)
    accent = _rgb(palette.accent)
    accent2 = _rgb(palette.accent2)
    light = _rgb(palette.highlight)
    near_black = (12, 17, 29)

    # 背景：从上到下的深色渐变，中间带一点色盘的主色氛围。
    bg_top = _mix(near_black, ink, 0.45)
    bg_bottom = _mix(near_black, _rgb(palette.shade), 0.38)
    base = Image.new("RGBA", (width, height), _rgba(bg_top))
    bg_draw = ImageDraw.Draw(base)
    for y in range(height):
        bg_draw.line((0, y, width, y), fill=_rgba(_mix(bg_top, bg_bottom, y / (height - 1))))
    # 背景装饰：右上角的大色块和细小星点
    deco = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco)
    dd.ellipse((690, -160, 1110, 260), fill=_rgba(body, 28))
    dd.ellipse((740, -110, 1060, 210), outline=_rgba(body, 34), width=2)
    for sx, sy, sr in ((884, 92, 4), (930, 170, 2), (842, 218, 3), (62, 78, 3), (888, 540, 3), (692, 586, 2), (760, 90, 2)):
        dd.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=_rgba(accent2 if (sx + sy) % 2 else light, 105))
    base = Image.alpha_composite(base, deco)

    # 左侧展示面板
    panel_left, panel_top, panel_right, panel_bottom = 62, 104, 462, 504
    panel = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    pd = ImageDraw.Draw(panel)
    pd.rounded_rectangle((panel_left, panel_top, panel_right, panel_bottom), radius=36, fill=_rgba(_mix(ink, near_black, 0.16), 255), outline=_rgba(_mix(body, near_black, 0.15), 130), width=2)
    base = Image.alpha_composite(base, panel)

    # 棋盘格背景：用两种深色块交替
    checker = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    cd = ImageDraw.Draw(checker)
    tile = 28
    c1 = _rgba(_mix(ink, near_black, 0.30))
    c2 = _rgba(_mix(ink, near_black, 0.44))
    for row, y in enumerate(range(panel_top + 24, panel_bottom - 24, tile)):
        for col, x in enumerate(range(panel_left + 24, panel_right - 24, tile)):
            cd.rectangle((x, y, min(x + tile - 1, panel_right - 25), min(y + tile - 1, panel_bottom - 25)), fill=c1 if (row + col) % 2 == 0 else c2)
    # 用圆角遮罩裁出内嵌棋盘格
    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).rounded_rectangle((panel_left + 14, panel_top + 14, panel_right - 14, panel_bottom - 14), radius=24, fill=255)
    inner_alpha = Image.composite(checker.getchannel("A"), Image.new("L", (width, height), 0), mask)
    base.paste(checker, (0, 0), inner_alpha)

    # 把角色的第一帧放大贴到面板中央（最近邻，保持像素硬边）
    frame = document.frames[0]
    scale = max(1, 312 // max(frame.width, frame.height))
    sprite = frame_to_image(frame, scale=scale)
    sx = panel_left + (panel_right - panel_left - sprite.width) // 2
    sy = panel_top + (panel_bottom - panel_top - sprite.height) // 2
    base.alpha_composite(sprite, (sx, sy))

    # 面板顶部和底部的小标签
    draw = ImageDraw.Draw(base)
    _draw_text(draw, (panel_left + 28, panel_top + 21), "SPRITE  01", _font(13, True), _rgba(light, 145))
    _draw_text(draw, (panel_right - 28, panel_bottom - 26), f"{document.width} × {document.height} px", _font(14), _rgba(light, 130), "ra")

    # 右侧文字信息
    x = 516
    _draw_text(draw, (x, 100), "idiom的像素工厂  /  角色档案", _font(16, True), _rgba(accent, 255))
    name = document.name or "未命名角色"
    name_size = _fit_font_size(name, 390, 72, 42, True)
    _draw_text(draw, (x - 4, 132), name, _font(name_size, True), _rgba(light, 255))
    _draw_text(draw, (x, 246), f"{species_name}   ·   {tagline}", _font(22), _rgba(_mix(light, body, 0.34), 255))

    # 性格标签
    traits = list(species.traits[:2]) if species else []
    tx = x
    for trait in traits:
        font = _font(18, True)
        tw = int(font.getlength(trait)) + 30
        draw.rounded_rectangle((tx, 306, tx + tw, 344), radius=19, fill=_rgba(_mix(ink, accent, 0.2), 255), outline=_rgba(accent, 120), width=1)
        _draw_text(draw, (tx + 15, 315), trait, font, _rgba(light, 240))
        tx += tw + 10

    # 信息行：色盘、来源种子、动画
    info = [
        ("色盘", f"{palette.name}  ·  {palette.mood}"),
        ("种子", f"#{document.seed:06d}"),
        ("动画", f"{len(document.frames)} 帧  ·  {document.fps} FPS"),
    ]
    y = 386
    for label, value in info:
        _draw_text(draw, (x, y), label, _font(17), _rgba(body, 255))
        _draw_text(draw, (x + 68, y), value, _font(20, True), _rgba(light, 245))
        draw.line((x, y + 34, 892, y + 34), fill=_rgba(light, 30), width=1)
        y += 52

    _draw_text(draw, (x, 575), "把一个小小的想法，养成像素世界的小居民。", _font(15), _rgba(light, 130))
    _draw_text(draw, (62, 584), f"{APP_NAME}  ·  v{__version__}", _font(14), _rgba(light, 110))
    base.convert("RGB").save(target, format="PNG")
    return target


__all__ = [
    "export_character_card",
    "export_frame_png",
    "export_gif",
    "export_spritesheet",
    "sanitize_filename",
]
