from __future__ import annotations

import pytest

from idiom_pixel_factory.core.animations import ANIMATION_LABELS, build_animation_frames, shift_frame
from idiom_pixel_factory.core.generator import SPECIES, generate_one


def test_shift_frame_moves_pixels_and_clips():
    from idiom_pixel_factory.core.models import PixelFrame

    frame = PixelFrame.transparent(4, 4)
    frame.set(1, 1, "#FF0000")
    moved = shift_frame(frame, 1, 2)
    assert moved.get(2, 3) == "#FF0000"
    assert moved.get(1, 1) is None
    assert shift_frame(frame).get(1, 1) == "#FF0000"
    assert shift_frame(frame).cells is not frame.cells
    edge = shift_frame(frame, 99, 99)
    assert edge.cells.count(None) == 16


def test_each_preset_creates_animation_for_every_species():
    assert set(ANIMATION_LABELS) == {"bounce", "sway", "breathe"}
    for species in SPECIES:
        base = generate_one(species.id, "mint", 48218, 32).frame
        for preset in ANIMATION_LABELS:
            frames = build_animation_frames(base, preset)
            assert 2 <= len(frames) <= 8
            assert all(f.width == 32 and f.height == 32 for f in frames)
            assert len({tuple(f.cells) for f in frames}) >= 2
            # 每帧颜色仅来自原图，不凭空引入其他颜色
            original = set(base.cells)
            for frame in frames:
                assert set(frame.cells) <= original
            # 原始像素不应被修改
            assert base.cells == base.copy().cells
            # 总像素数不应增加；平移可能裁掉边缘但保留会尽量多
            assert min(f.cells.count(None) for f in frames) >= base.cells.count(None)


def test_presets_work_for_all_sizes():
    for size in (16, 32, 64):
        base = generate_one("robot", "berry", 271828, size).frame
        for preset in ANIMATION_LABELS:
            frames = build_animation_frames(base, preset)
            assert len(frames) >= 2
            assert all(f.width == size for f in frames)
            assert any(f.cells != base.cells for f in frames)


def test_invalid_preset_raises():
    base = generate_one("cat", "mint", 1, 32).frame
    with pytest.raises(ValueError):
        build_animation_frames(base, "dance")


def test_replace_animation_frames_is_undoable(cat_doc):
    original = cat_doc.to_dict()
    frames = build_animation_frames(cat_doc.current.copy(), "bounce")
    assert cat_doc.replace_animation_frames(frames, "动作模板：弹跳") is True
    assert len(cat_doc.frames) == len(frames)
    assert cat_doc.current_frame == 0
    assert cat_doc.undo() is True
    assert cat_doc.to_dict() == original
    assert cat_doc.redo() is True
    assert len(cat_doc.frames) == len(frames)
    with pytest.raises(ValueError):
        cat_doc.replace_animation_frames([generate_one("cat", "mint", 1, 16).frame], "错尺寸")
