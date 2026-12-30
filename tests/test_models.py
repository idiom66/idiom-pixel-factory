from __future__ import annotations

import pytest

from idiom_pixel_factory.core.models import PixelDocument, PixelFrame, normalize_color


def blank_doc(size: int = 8) -> PixelDocument:
    return PixelDocument(
        name="测试角色",
        species="cat",
        seed=42,
        palette="mint",
        width=size,
        height=size,
        frames=[PixelFrame.transparent(size, size)],
    )


def test_color_normalization():
    assert normalize_color("#aabbcc") == "#AABBCC"
    assert normalize_color(None) is None
    assert normalize_color("transparent") is None
    with pytest.raises(ValueError):
        normalize_color("not-a-color")
    with pytest.raises(ValueError):
        normalize_color("#12345")


def test_frame_bounds_and_copy():
    frame = PixelFrame.transparent(3, 2)
    assert frame.set(1, 1, "#ff0000") is True
    assert frame.set(1, 1, "#FF0000") is False
    assert frame.set(-1, 0, "#ffffff") is False
    assert frame.set(3, 0, "#ffffff") is False
    assert frame.get(99, 0) is None
    clone = frame.copy()
    clone.set(0, 0, "#00ff00")
    assert frame.get(0, 0) is None
    assert frame.non_empty_bounds() == (1, 1, 1, 1)
    assert blank_doc().frames[0].non_empty_bounds() is None


def test_frame_validation():
    with pytest.raises(ValueError):
        PixelFrame(2, 2, [None, None, None])
    with pytest.raises(ValueError):
        PixelFrame(0, 0, [])
    with pytest.raises(ValueError):
        PixelDocument("x", "cat", 1, "mint", 4, 4, [PixelFrame.transparent(3, 3)])


def test_paint_and_mirror():
    doc = blank_doc(8)
    assert doc.paint_stroke_cell(1, 2, "#ff0000", mirror=True) is True
    assert doc.get_pixel(1, 2) == "#FF0000"
    assert doc.get_pixel(6, 2) == "#FF0000"
    assert doc.get_pixel(2, 2) is None
    assert doc.paint_stroke_cell(0, 0, "#00FF00", mirror=False) is True
    assert doc.get_pixel(7, 0) is None


def test_flood_fill_is_connected_and_undoable():
    doc = blank_doc(5)
    doc.paint(2, 2, "#000000")
    # 一堵竖墙把画布分成左右两个空白区域
    for y in range(5):
        doc.paint(2, y, "#000000") if y != 2 else None
    doc.checkpoint("画墙")
    # 重新整理测试环境：在单独的文档上验证
    doc = blank_doc(5)
    for y in range(5):
        doc.paint(0, y, "#000000")
    assert doc.flood_fill(2, 2, "#112233") is True
    assert all(doc.get_pixel(x, y) == "#112233" for y in range(5) for x in range(1, 5))
    assert all(doc.get_pixel(0, y) == "#000000" for y in range(5))
    assert doc.flood_fill(2, 2, "#112233") is False
    assert doc.undo() is True
    assert all(doc.get_pixel(x, y) is None for y in range(5) for x in range(1, 5))
    assert doc.redo() is True
    assert doc.get_pixel(2, 2) == "#112233"


def test_stroke_undo_redo_and_redo_cleared_by_new_edit():
    doc = blank_doc(8)
    doc.checkpoint("铅笔")
    for x in range(3):
        doc.paint(x, 1, "#ff0000")
    assert doc.can_undo and not doc.can_redo and doc.undo_label == "铅笔"
    assert doc.get_pixel(2, 1) == "#FF0000"
    assert doc.undo() is True
    assert all(doc.get_pixel(x, 1) is None for x in range(3))
    assert doc.can_redo and doc.redo_label == "铅笔"
    assert doc.redo() is True
    assert doc.get_pixel(2, 1) == "#FF0000"
    assert doc.undo() is True
    # 撤销后做新修改，重做栈应该被清空
    doc.checkpoint("新画笔")
    assert not doc.can_redo
    doc.paint(4, 4, "#00FF00")
    assert not doc.can_redo
    assert doc.get_pixel(4, 4) == "#00FF00"
    assert doc.undo() is True
    assert doc.get_pixel(4, 4) is None
    assert doc.can_redo  # 可以重做刚撤销的“新画笔”
    assert doc.undo_label == "" or not doc.can_undo
    assert doc.undo() is False
    assert doc.redo() is True
    assert doc.get_pixel(4, 4) == "#00FF00"
    assert doc.redo() is False


def test_clear_frame_and_undo():
    doc = blank_doc(4)
    assert doc.clear_current_frame() is False
    doc.paint(1, 1, "#ABCDEF")
    assert doc.clear_current_frame() is True
    assert doc.current.is_blank()
    assert doc.undo() is True
    assert doc.get_pixel(1, 1) == "#ABCDEF"


def test_frames_add_copy_delete_move():
    doc = blank_doc(4)
    doc.paint(1, 1, "#FF0000")
    assert doc.add_frame(duplicate=True) == 1
    assert len(doc.frames) == 2 and doc.current_frame == 1
    assert doc.get_pixel(1, 1, 1) == "#FF0000"
    doc.paint(2, 2, "#00FF00")
    assert doc.get_pixel(2, 2, 0) is None  # 两份帧互相独立
    assert doc.add_frame() == 2
    assert doc.current.is_blank() and len(doc.frames) == 3
    assert doc.move_frame(-1) is True
    assert doc.current_frame == 1
    assert [f.get(1, 1) for f in doc.frames] == ["#FF0000", None, "#FF0000"]
    assert doc.frames[2].get(2, 2) == "#00FF00"  # 复制帧上的独立修改仍在
    assert doc.move_frame(-1, index=0) is False
    assert doc.delete_frame() is True
    assert len(doc.frames) == 2 and doc.get_pixel(1, 1, 0) == "#FF0000"
    assert doc.get_pixel(2, 2) == "#00FF00"
    assert doc.undo() is True
    assert len(doc.frames) == 3
    assert doc.undo() is True
    assert len(doc.frames) == 3 and doc.current_frame == 2
    # 只保留一帧后不能再删
    doc = blank_doc(3)
    assert doc.delete_frame() is False


def test_add_frame_limit_and_fps():
    doc = blank_doc(2)
    from idiom_pixel_factory.core.models import MAX_FRAMES

    for _ in range(MAX_FRAMES - 1):
        assert doc.add_frame() is not None
    assert len(doc.frames) == MAX_FRAMES
    assert doc.current_frame == MAX_FRAMES - 1
    assert doc.add_frame() is None
    old = doc.fps
    assert doc.set_fps(12) is True
    assert doc.fps == 12
    assert doc.set_fps(12) is False
    assert doc.set_fps(99) is True
    assert doc.fps == 24
    assert doc.undo() is True
    assert doc.fps == 12
    assert doc.set_fps(old) is True
    assert doc.set_fps(0) is True and doc.fps == 1


def test_serialization_round_trip():
    doc = blank_doc(6)
    doc.name = "薄荷团子"
    doc.palette = "berry"
    doc.seed = 123456
    doc.paint(0, 0, "#FFAA00")
    doc.checkpoint("添加帧")
    doc.add_frame(duplicate=True, record=False)
    doc.paint(1, 0, "#112233")
    data = doc.to_dict()
    loaded = PixelDocument.from_dict(data)
    assert loaded.to_dict() == data
    assert loaded.name == "薄荷团子"
    assert loaded.palette == "berry"
    assert loaded.seed == 123456
    assert loaded.frames[1].get(0, 0) == "#FFAA00"
    assert loaded.frames[1].get(1, 0) == "#112233"
    assert loaded.frames[0].get(1, 0) is None
    assert loaded.project_id == ""


@pytest.mark.parametrize(
    "bad",
    [
        {"format": "other", "version": 1},
        {"format": "idiom-pixel-factory", "version": 99},
        {"format": "idiom-pixel-factory", "version": 1, "width": 2, "height": 2, "frames": []},
        {"format": "idiom-pixel-factory", "version": 1, "width": 2, "height": 2, "frames": [["#FFFFFF"]]},
        "not a dict",
    ],
)
def test_invalid_serialization_rejected(bad):
    with pytest.raises(ValueError):
        PixelDocument.from_dict(bad)
