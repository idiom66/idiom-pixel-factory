"""在无界面 Qt 平台上运行真实控件的交互测试。"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from idiom_pixel_factory import APP_NAME
from idiom_pixel_factory.core.projects import ProjectStore
from idiom_pixel_factory.ui.main_window import MainWindow


def pump(ms: int = 25) -> None:
    QTest.qWait(ms)
    QApplication.processEvents()


@pytest.fixture
def window(qapp, tmp_path):
    store = ProjectStore(tmp_path / "projects")
    win = MainWindow(store=store, initial_seed=48213)
    win.show()
    pump(120)
    yield win
    win._autosave_timer.stop()
    win.studio.stop_playback()
    win._dirty = False
    win.close()
    pump(30)


def open_selected(window: MainWindow) -> None:
    window.generator.take_button.click()
    pump(100)
    assert window.stack.currentIndex() == 1
    assert window.studio.document is not None


def canvas_point(canvas, x: int, y: int) -> QPoint:
    return QPoint(
        int(canvas.MARGIN + (x + 0.5) * canvas.zoom),
        int(canvas.MARGIN + (y + 0.5) * canvas.zoom),
    )


def click_canvas(canvas, x: int, y: int) -> None:
    QTest.mouseClick(canvas, Qt.MouseButton.LeftButton, pos=canvas_point(canvas, x, y))
    pump(20)


def send_drag(canvas, start: tuple[int, int], end: tuple[int, int]) -> None:
    """真实按下 → 发送带左键的移动事件 → 抬起。"""
    p1 = canvas_point(canvas, *start)
    p2 = canvas_point(canvas, *end)
    QTest.mousePress(canvas, Qt.MouseButton.LeftButton, pos=p1)
    event = QMouseEvent(
        QEvent.Type.MouseMove,
        QPointF(p2),
        QPointF(canvas.mapToGlobal(p2)),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(canvas, event)
    QTest.mouseRelease(canvas, Qt.MouseButton.LeftButton, pos=p2)
    pump(20)


def blank_cell(doc) -> tuple[int, int]:
    for y in range(doc.height):
        for x in range(doc.width):
            if doc.get_pixel(x, y) is None:
                # 选择不在最边缘的一格，避开圆角/滚动边缘
                if 1 <= x < doc.width - 1 and 1 <= y < doc.height - 1:
                    return x, y
    raise AssertionError("画面没有空白像素格")


def opaque_cell(doc) -> tuple[int, int]:
    for y in range(doc.height):
        for x in range(doc.width):
            if doc.get_pixel(x, y) is not None:
                return x, y
    raise AssertionError("画面没有不透明像素")


def test_window_title_and_initial_generator(window):
    assert window.windowTitle().startswith(APP_NAME)
    assert window.stack.count() == 3
    assert window.stack.currentIndex() == 0
    assert window.nav_buttons[0].isChecked()
    assert window.generator.base_seed == 48213
    assert len(window.generator.candidates) == 6
    assert len(window.generator.cards) == 6
    assert window.generator.selected_index == 0
    assert window.generator.cards[0].property("selected") == "true"
    assert window.generator.cards[1].property("selected") == "false"
    assert window.generator.take_button.isEnabled()
    assert "已选中" in window.generator.selection_label.text()
    assert window.generator.candidates[0].name in window.generator.selection_label.text()
    assert window.generator.palette_buttons["mint"].isChecked()
    assert window.generator.size_buttons[32].isChecked()
    assert window.generator.species_cards["cat"].property("selected") == "true"
    assert "种子 048213" in window.generator.results_meta.text()
    assert len(window.studio.frame_thumbs) == 0


def test_generator_selection_and_controls(window):
    gen = window.generator
    first = gen.candidates[0]

    # 点击第三张候选卡
    third = gen.cards[2]
    QTest.mouseClick(third, Qt.MouseButton.LeftButton, pos=third.rect().center())
    pump()
    assert gen.selected_index == 2
    assert gen.cards[2].property("selected") == "true"
    assert gen.cards[0].property("selected") == "false"
    assert gen.candidates[2].name in gen.selection_label.text()
    third_text = third.select_hint.text()
    assert "已选中" in third_text

    # 切配色按钮 → 重新生成，保留选中序号
    gen.palette_buttons["tangerine"].click()
    pump(40)
    assert gen.palette_id == "tangerine"
    assert all(c.palette == "tangerine" for c in gen.candidates)
    assert len(gen.candidates) == 6
    assert gen.selected_index == 2
    assert all("橘子汽水" in (c.palette_name or "") for c in gen.candidates)

    # 切换尺寸
    gen.size_buttons[64].click()
    pump(40)
    assert gen.size == 64
    assert all(c.frame.width == 64 and c.frame.height == 64 for c in gen.candidates)
    assert gen.size_buttons[64].isChecked() and not gen.size_buttons[32].isChecked()

    # 点击自定义物种卡（真实鼠标事件）
    fox_card = gen.species_cards["fox"]
    QTest.mouseClick(fox_card, Qt.MouseButton.LeftButton, pos=fox_card.rect().center())
    pump(50)
    assert gen.species_id == "fox"
    assert all(c.species == "fox" for c in gen.candidates)
    assert gen.species_cards["fox"].property("selected") == "true"
    assert gen.species_cards["cat"].property("selected") == "false"
    assert "狐狸" in gen.results_meta.text()

    # 输入固定种子并回车
    gen.seed_edit.setText("123456")
    QTest.keyClick(gen.seed_edit, Qt.Key.Key_Return)
    pump(50)
    assert gen.base_seed == 123456
    assert [c.seed for c in gen.candidates[:3]] == [123456, 123461, 123466]
    snapshot = [c.frame.cells for c in gen.candidates]
    gen._refresh_candidates()
    pump(20)
    assert [c.frame.cells for c in gen.candidates] == snapshot
    assert first.name != gen.candidates[0].name or first.species != "fox"

    # 无效种子文字恢复为当前种子，不崩溃
    gen.seed_edit.setText("abc")
    gen._apply_seed_from_edit()
    assert gen.seed_edit.text() == "123456"
    assert gen.base_seed == 123456

    # 点击“换一颗新种子”会换种子和候选
    gen.generate_button.click()
    pump(80)
    assert gen.base_seed != 123456
    assert len(gen.candidates) == 6
    assert len(gen.cards) == 6
    assert all(c.species == "fox" and c.frame.width == 64 for c in gen.candidates)


def test_open_character_in_studio_and_initial_state(window):
    gen = window.generator
    third = gen.cards[2]
    chosen = third.character
    QTest.mouseClick(third, Qt.MouseButton.LeftButton, pos=third.rect().center())
    pump()
    open_selected(window)
    studio = window.studio
    doc = studio.document
    assert doc is not None
    assert doc.name == chosen.name
    assert doc.species == "cat"
    assert doc.width == 32 and len(doc.frames) == 1
    assert doc.project_id
    assert window.store.list_projects()[0].project_id == doc.project_id
    assert window._dirty is False
    assert window.nav_buttons[1].isChecked() and not window.nav_buttons[0].isChecked()
    assert studio.canvas.doc is doc
    assert studio.name_edit.text() == chosen.name
    assert len(studio.frame_thumbs) == 1
    assert studio.undo_button.isEnabled() is False
    assert studio.redo_button.isEnabled() is False
    assert studio.delete_frame_button.isEnabled() is False
    assert studio.fps_spin.value() == 6
    assert "32×32" in studio.frame_header_label.text()
    assert studio.info_seed.text() == f"#{chosen.seed:06d}"
    assert len(studio.swatch_buttons) == 8
    assert studio.current_color == studio.palette.accent.upper()
    assert studio.canvas.grab().width() > 100


def test_canvas_pencil_drag_undo_redo_and_save(window):
    open_selected(window)
    studio = window.studio
    doc = studio.doc
    canvas = studio.canvas
    assert doc is not None
    color = studio.current_color
    x, y = blank_cell(doc)
    click_canvas(canvas, x, y)
    assert doc.get_pixel(x, y) == color
    assert window._dirty is True
    assert window._autosave_timer.isActive()
    assert "保存修改" == studio.save_button.text()
    assert studio.undo_button.isEnabled() and not studio.redo_button.isEnabled()
    assert len(doc.frames) == 1 and doc.current_frame == 0
    assert window.store.load(doc.project_id).get_pixel(x, y) is None  # 还没保存

    studio.undo_button.click()
    pump()
    assert doc.get_pixel(x, y) is None
    assert not studio.undo_button.isEnabled()
    assert studio.redo_button.isEnabled()
    studio.redo_button.click()
    pump()
    assert doc.get_pixel(x, y) == color

    # 画布像素修改后，时间线缩略图重建为 1 个；保存按钮写回本地
    studio.save_button.click()
    pump(60)
    assert window._dirty is False
    assert not window._autosave_timer.isActive()
    assert window.store.load(doc.project_id).get_pixel(x, y) == color
    assert studio.name_edit.text() in window.store.load(doc.project_id).name

    # 拖动画一条线（包括中间格），并开左右对称
    studio.symmetry_check.setChecked(True)
    pump()
    assert canvas.symmetry is True
    # 选择一行完全透明的像素拖动
    row = next(
        (yy for yy in range(2, doc.height - 2) if all(doc.get_pixel(xx, yy) is None for xx in range(3, 12))),
        None,
    )
    assert row is not None
    send_drag(canvas, (4, row), (7, row))
    for cx in range(4, 8):
        assert doc.get_pixel(cx, row) == color, f"拖动漏掉了 ({cx},{row})"
        assert doc.get_pixel(doc.width - 1 - cx, row) == color, "对称位置没有画上"
    # 一次拖动只产生一个撤销记录
    studio.undo_button.click()
    pump()
    for cx in range(4, 8):
        assert doc.get_pixel(cx, row) is None
        assert doc.get_pixel(doc.width - 1 - cx, row) is None
    studio.symmetry_check.setChecked(False)

    # 网格开关与缩放
    studio.grid_check.setChecked(False)
    assert canvas.show_grid is False
    studio.grid_check.setChecked(True)
    old_zoom = canvas.zoom
    studio.canvas.set_zoom(old_zoom + 1)
    assert studio.zoom_label.text() == f"×{old_zoom + 1}"
    studio._zoom_fit()
    assert canvas.zoom == canvas.fit_zoom()
    assert studio.zoom_label.text() == f"×{canvas.fit_zoom()}"


def test_canvas_fill_eraser_eyedropper_and_custom_color(window):
    open_selected(window)
    studio = window.studio
    doc = studio.doc
    canvas = studio.canvas
    assert doc is not None

    # 油漆桶：点击空白外部区域，填充连通区域，不覆盖已有角色
    studio.tool_buttons["fill"].click()
    assert canvas.tool == "fill"
    assert studio.tool_buttons["fill"].isChecked()
    blank_before = [c for c in doc.current.cells].count(None)
    assert blank_before > 0
    studio.set_color("#123456")
    click_canvas(canvas, 0, 0)
    assert canvas.tool == "fill"
    assert doc.get_pixel(0, 0) == "#123456"
    # 已有的不透明像素没变（除非恰好是空白区域）
    assert sum(1 for c in doc.current.cells if c == "#123456") > 1
    studio.undo_button.click()
    pump()
    assert doc.get_pixel(0, 0) is None

    # 橡皮擦：擦掉一个原本有颜色的像素
    ox, oy = opaque_cell(doc)
    original = doc.get_pixel(ox, oy)
    studio.tool_buttons["eraser"].click()
    click_canvas(canvas, ox, oy)
    assert doc.get_pixel(ox, oy) is None
    assert studio.tool_buttons["eraser"].isChecked()
    studio.undo_button.click()
    pump()
    assert doc.get_pixel(ox, oy) == original

    # 取色器：点已有颜色，画笔自动换成它
    studio.tool_buttons["eyedropper"].click()
    click_canvas(canvas, ox, oy)
    assert studio.current_color == original
    assert studio.color_hex_label.text() == original
    # 取透明像素不会改变当前颜色，只给提示
    bx, by = blank_cell(doc)
    studio.tool_buttons["eyedropper"].click()
    click_canvas(canvas, bx, by)
    assert studio.current_color == original

    # 自定义颜色与调色板按钮都会同步画笔颜色
    studio.set_color("#abcdef")
    assert canvas.color == "#ABCDEF"
    assert studio.color_hex_label.text() == "#ABCDEF"
    swatch = studio.swatch_buttons[0][0]
    studio.set_color(swatch)
    assert studio.current_color == swatch.upper()


def test_timeline_duplicate_edit_delete_move_and_presets(window):
    open_selected(window)
    studio = window.studio
    doc = studio.doc
    canvas = studio.canvas
    assert doc is not None
    # 初始不能播放
    studio.play_button.click()
    pump()
    assert studio.playing is False and len(doc.frames) == 1

    # 复制帧
    studio.duplicate_frame_button.click()
    pump(40)
    assert len(doc.frames) == 2
    assert doc.current_frame == 1
    assert len(studio.frame_thumbs) == 2
    assert studio.frame_thumbs[1].property("selected") == "true"
    assert studio.delete_frame_button.isEnabled()
    assert studio.undo_button.isEnabled()
    assert window._dirty is True

    # 在第二帧画一笔，第一帧保持原样
    studio.set_color("#EE5566")
    bx, by = blank_cell(doc)
    click_canvas(canvas, bx, by)
    assert doc.frames[1].get(bx, by) == "#EE5566"
    assert doc.frames[0].get(bx, by) is None

    # 切换帧、洋葱皮
    QTest.mouseClick(studio.frame_thumbs[0], Qt.MouseButton.LeftButton, pos=studio.frame_thumbs[0].rect().center())
    pump(30)
    assert doc.current_frame == 0
    studio.onion_check.setChecked(True)
    assert canvas.onion_skin is True
    studio.onion_check.setChecked(False)
    assert canvas.onion_skin is False
    # 帧前移/后移
    studio.move_right_button.click()
    pump(30)
    assert doc.current_frame == 1
    studio.move_left_button.click()
    pump(30)
    assert doc.current_frame == 0

    # 添加空白帧、删除当前帧（非最后）
    studio.add_frame_button.click()
    pump(30)
    assert len(doc.frames) == 3 and doc.current.is_blank()
    studio.delete_frame_button.click()
    pump(30)
    assert len(doc.frames) == 2

    # 帧率 + / -
    old_fps = doc.fps
    studio.fps_plus_button.click()
    pump(20)
    assert doc.fps == old_fps + 1
    assert studio.fps_spin.value() == old_fps + 1
    studio.fps_minus_button.click()
    pump(20)
    assert doc.fps == old_fps

    # 动作模板：单帧或多帧都可替换；撤销可恢复
    before_preset = [frame.cells.copy() for frame in doc.frames]
    studio.apply_preset("bounce", confirm=False)
    pump(50)
    # 离画布边缘很近的角色可安全移动的留白少，可能是 2 帧的小幅弹跳
    assert len(doc.frames) >= 2
    assert [frame.cells for frame in doc.frames] != before_preset
    assert len(studio.frame_thumbs) == len(doc.frames)
    bounced_count = len(doc.frames)
    preset_frames = [frame.cells.copy() for frame in doc.frames]
    studio.undo_button.click()
    pump(30)
    assert [frame.cells for frame in doc.frames] == before_preset
    studio.redo_button.click()
    pump(30)
    assert len(doc.frames) == bounced_count
    assert [frame.cells for frame in doc.frames] == preset_frames

    # 播放预览
    studio.toggle_playback()
    assert studio.playing is True
    assert studio.play_button.text().startswith("■")
    start_frame = doc.current_frame
    changed = False
    for _ in range(30):
        pump(40)
        if doc.current_frame != start_frame:
            changed = True
            break
    assert changed, "播放预览时当前帧没有变化"
    studio.stop_playback()
    pump(20)
    assert studio.playing is False
    assert studio.play_button.text().startswith("▶")


def test_rename_export_and_gallery_open(window, tmp_path):
    open_selected(window)
    studio = window.studio
    doc = studio.doc
    assert doc is not None
    studio.name_edit.setText("薄荷小队长")
    QTest.keyClick(studio.name_edit, Qt.Key.Key_Return)
    pump(30)
    assert doc.name == "薄荷小队长"
    assert window._dirty is True
    assert window.save_current(silent=False) is True
    assert window._dirty is False
    loaded = window.store.load(doc.project_id)
    assert loaded.name == "薄荷小队长"

    # 通过 StudioPage 的导出通路实际写出四种文件
    out_dir = tmp_path / "exports"
    for kind, filename in (("png", "frame.png"), ("gif", "anim.gif"), ("sheet", "sheet.png"), ("card", "card.png")):
        result = studio.export_to(kind, out_dir / filename)
        assert result is not None and result.exists() and result.stat().st_size > 0
    assert (out_dir / "sheet.json").exists()
    assert (out_dir / "sheet.json").read_text(encoding="utf-8").count('"frameCount"') == 1
    studio.export_to("unknown", out_dir / "x.png") is None

    # 去作品库：有作品时隐藏空状态，显示一张卡
    window.nav_buttons[2].click()
    pump(80)
    assert window.stack.currentIndex() == 2
    assert window.nav_buttons[2].isChecked()
    gallery = window.gallery
    assert len(gallery.cards) == 1
    assert gallery.empty_widget.isVisible() is False
    assert gallery.count_badge.text() == "共 1 件作品"
    card = gallery.cards[0]
    assert card.summary.name == "薄荷小队长"
    assert str(gallery.store.root) in gallery.path_label.toolTip()

    # 通过信号打开保存的作品，回到工作室
    card.openRequested.emit(doc.project_id)
    pump(80)
    assert window.stack.currentIndex() == 1
    assert window.studio.document is not None
    assert window.studio.document.name == "薄荷小队长"
    assert window._dirty is False

    # 回工坊时能拿到一颗新种子
    window.nav_buttons[0].click()
    pump(50)
    previous_seed = window.generator.base_seed
    window.nav_buttons[2].click()
    pump(60)
    window.gallery.newCharacter.emit()
    pump(80)
    assert window.stack.currentIndex() == 0
    assert window.generator.base_seed != previous_seed
    assert len(window.generator.cards) == 6


def test_gallery_empty_state_and_delete(window, monkeypatch):
    assert window.stack.currentIndex() == 0
    window.nav_buttons[2].click()
    pump(80)
    gallery = window.gallery
    assert window.stack.currentIndex() == 2
    assert gallery.cards == []
    assert gallery.empty_widget.isVisible() is True
    assert gallery.count_badge.text() == "共 0 件作品"
    # 回到工坊创建并保存一个角色，再前往作品库
    window.navigate_to(0)
    pump(40)
    open_selected(window)
    pid = window.studio.document.project_id
    window.nav_buttons[2].click()
    pump(80)
    gallery = window.gallery
    assert len(gallery.cards) == 1
    # 确认删除对话框：测试中替用户点“是”
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.Yes)
    gallery._confirm_delete(pid)
    pump(80)
    assert window.store.list_projects() == []
    assert gallery.cards == []
    assert gallery.empty_widget.isVisible() is True
    assert window._dirty is False


def test_autosave_and_close_flush(window, tmp_path):
    open_selected(window)
    studio = window.studio
    doc = studio.doc
    assert doc is not None
    bx, by = blank_cell(doc)
    studio.set_color("#00BBCC")
    click_canvas(studio.canvas, bx, by)
    assert window._dirty is True
    # 触发一次自动保存（相当于定时器到点）
    window._autosave()
    pump(30)
    assert window._dirty is False
    assert "已保存" in studio.save_button.text()
    assert window.store.load(doc.project_id).get_pixel(bx, by) == "#00BBCC"
    # 再改一次，直接关闭窗口也应保存到本地
    studio.set_color("#DD3377")
    ox, oy = opaque_cell(doc)
    click_canvas(studio.canvas, ox, oy)
    assert window._dirty is True
    pid = doc.project_id
    window.close()
    pump(80)
    assert window.store.load(pid).get_pixel(ox, oy) == "#DD3377"
    # 让夹具关闭不重复保存
    window._dirty = False


def test_studio_nav_disabled_without_character(window):
    # 未选择角色时点“像素工作室”应该留在工坊并给出提示
    window.nav_buttons[1].click()
    pump(60)
    assert window.stack.currentIndex() == 0
    assert window.nav_buttons[0].isChecked()
    assert not window.nav_buttons[1].isChecked()
    assert window.studio.document is None
