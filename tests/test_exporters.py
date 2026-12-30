from __future__ import annotations

import json

from PIL import Image

from idiom_pixel_factory.core.animations import build_animation_frames
from idiom_pixel_factory.core.exporters import (
    export_character_card,
    export_frame_png,
    export_gif,
    export_spritesheet,
    sanitize_filename,
)


def test_sanitize_filename():
    cleaned = sanitize_filename('a<b>:"/\\|?*c')
    assert "a" in cleaned and "c" in cleaned
    assert not any(char in cleaned for char in '<>:"/\\|?*')
    assert sanitize_filename("   ") == "idiom角色"
    assert len(sanitize_filename("很长的名字" * 30)) <= 40
    assert sanitize_filename("星尘绒球") == "星尘绒球"


def test_png_export_transparent_and_scaled(tmp_path, cat_doc):
    frame = cat_doc.current
    out = export_frame_png(frame, tmp_path / "nested" / "frame.png")
    image = Image.open(out)
    assert image.format == "PNG"
    assert image.mode == "RGBA"
    assert image.size == (32, 32)
    assert image.getpixel((0, 0))[3] == 0
    opaque = sum(1 for pixel in image.getdata() if pixel[3] > 0)
    assert opaque > 280
    big = export_frame_png(frame, tmp_path / "frame8.png", scale=8)
    big_image = Image.open(big)
    assert big_image.size == (256, 256)
    assert big_image.getpixel((0, 0))[3] == 0
    # 最近邻放大：2x2 同色
    # 找一个不透明像素验证块放大
    source = next((x, y) for y in range(32) for x in range(32) if frame.get(x, y) is not None)
    sx, sy = source
    rgb = Image.open(out).getpixel((sx, sy))[:3]
    for dy in range(8):
        for dx in range(8):
            assert big_image.getpixel((sx * 8 + dx, sy * 8 + dy))[:3] == rgb


def test_gif_export_animation_transparent(tmp_path, cat_doc):
    frames = build_animation_frames(cat_doc.current.copy(), "bounce")
    out = export_gif(frames, 8, tmp_path / "anim.gif")
    image = Image.open(out)
    assert image.format == "GIF"
    assert image.n_frames == len(frames)
    assert image.size == (32, 32)
    assert image.info.get("loop") == 0
    durations = []
    for index in range(image.n_frames):
        image.seek(index)
        durations.append(image.info.get("duration"))
    assert len(set(durations)) == 1
    # GIF 延迟以 10 毫秒为一档，8 FPS 会存成 120 毫秒（8.33 FPS）
    assert abs(durations[0] - 1000 / 8) <= 10
    # 透明背景不应该变成黑块
    rgba = image.convert("RGBA")
    assert rgba.getpixel((0, 0))[3] == 0
    assert any(rgba.getpixel((x, y))[3] > 0 for y in range(32) for x in range(32))


def test_gif_rejects_invalid_input(tmp_path, cat_doc):
    for fps in (0, 25, -1, 3.5, True):
        try:
            export_gif([cat_doc.current], fps, tmp_path / f"bad{fps}.gif")
        except ValueError:
            pass
        else:
            raise AssertionError("invalid fps should raise")
    try:
        export_gif([], 6, tmp_path / "empty.gif")
    except ValueError:
        pass
    else:
        raise AssertionError("empty frames should raise")
    for fps in (0, 25, "abc", 3.5):
        try:
            export_spritesheet([cat_doc.current], fps, tmp_path / f"bad{fps}.png")
        except ValueError:
            pass
        else:
            raise AssertionError("spritesheet invalid fps should raise")


def test_spritesheet_and_metadata(tmp_path, cat_doc):
    frames = build_animation_frames(cat_doc.current.copy(), "sway")
    result = export_spritesheet(frames, cat_doc.fps, tmp_path / "out" / "sheet.png", name="星尘绒球")
    sheet = Image.open(result["sheet"])
    assert sheet.size == (32 * len(frames), 32)
    assert sheet.mode == "RGBA"
    assert sheet.getpixel((0, 0))[3] == 0
    metadata = json.loads(result["metadata"].read_text(encoding="utf-8"))
    assert metadata["format"] == "idiom-pixel-factory-spritesheet"
    assert metadata["name"] == "星尘绒球"
    assert metadata["frameWidth"] == 32 and metadata["frameHeight"] == 32
    assert metadata["frameCount"] == len(frames)
    assert metadata["columns"] == len(frames) and metadata["rows"] == 1
    assert metadata["fps"] == cat_doc.fps
    assert metadata["image"] == "sheet.png"
    assert metadata["frames"][0]["x"] == 0
    assert metadata["frames"][-1]["x"] == 32 * (len(frames) - 1)
    assert all(item["durationMs"] == round(1000 / cat_doc.fps) for item in metadata["frames"])


def test_character_card_export(tmp_path, cat_doc):
    out = export_character_card(cat_doc, tmp_path / "cards" / "card.png")
    image = Image.open(out)
    assert image.size == (960, 640)
    assert image.format == "PNG"
    assert image.mode == "RGB"
    assert out.stat().st_size > 8000
    colors = image.getcolors(maxcolors=960 * 640)
    assert len(colors) > 30
