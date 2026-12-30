"""把像素帧转换成 RGBA 字节或 Pillow 图片，供界面显示与导出使用。"""

from __future__ import annotations

from functools import lru_cache

from PIL import Image

from .models import PixelFrame, normalize_color


@lru_cache(maxsize=256)
def hex_to_rgba(color: str) -> tuple[int, int, int, int]:
    color = normalize_color(color) or "#000000"
    return (int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16), 255)


def frame_rgba_bytes(frame: PixelFrame) -> bytes:
    """行优先 RGBA 字节流，透明像素为全 0。"""
    out = bytearray(frame.width * frame.height * 4)
    for index, color in enumerate(frame.cells):
        if color is not None:
            out[index * 4 : index * 4 + 4] = bytes(hex_to_rgba(color))
    return bytes(out)


def frame_to_image(frame: PixelFrame, *, scale: int = 1, background: str | None = None) -> Image.Image:
    """把帧变成 Pillow 图片；默认透明背景，scale 用最近邻放大。"""
    image = Image.frombytes("RGBA", (frame.width, frame.height), frame_rgba_bytes(frame))
    if scale != 1:
        image = image.resize((frame.width * scale, frame.height * scale), Image.Resampling.NEAREST)
    if background is not None:
        base = Image.new("RGBA", image.size, hex_to_rgba(background))
        base.alpha_composite(image)
        image = base
    return image


__all__ = ["frame_rgba_bytes", "frame_to_image", "hex_to_rgba"]
