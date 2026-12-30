"""像素工作室：画布编辑、调色板、动画时间线与作品导出。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..core.animations import ANIMATION_LABELS, ANIMATION_PRESETS, build_animation_frames
from ..core.exporters import (
    export_character_card,
    export_frame_png,
    export_gif,
    export_spritesheet,
    sanitize_filename,
)
from ..core.generator import SPECIES_BY_ID
from ..core.models import MAX_FRAMES, PixelDocument
from ..core.palettes import ROLE_LABELS, get_palette
from ..core.projects import default_export_dir
from .components import FrameThumb, PixelCanvas, make_label
from .theme import ACCENT, MUTED, TEXT, repolish


def _tiny_button(text: str, tooltip: str = "", role: str = "smallAction") -> QPushButton:
    button = QPushButton(text)
    button.setProperty("role", role)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    if tooltip:
        button.setToolTip(tooltip)
    button.setMinimumHeight(28)
    return button


def _square_button(text: str, tooltip: str) -> QPushButton:
    """小方形加减按钮：去掉左右内边距，让 - / + 字符有空间显示。"""
    button = _tiny_button(text, tooltip, role="outline")
    button.setFixedSize(30, 28)
    button.setStyleSheet("padding: 0px; font-size: 18px; font-weight: 800;")
    return button


class StudioPage(QWidget):
    """编辑页。时间线和画布共享同一个 PixelDocument。"""

    edited = Signal()
    saveRequested = Signal()
    notify = Signal(str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.doc: PixelDocument | None = None
        self.palette = get_palette("mint")
        self.current_color = self.palette.accent
        self.tool_buttons: dict[str, QPushButton] = {}
        self.swatch_buttons: list[tuple[str, QPushButton]] = []
        self.frame_thumbs: list[FrameThumb] = []
        self.playing = False
        self._loading = False
        self._play_timer = QTimer(self)
        self._play_timer.timeout.connect(self._advance_playback)
        self._build_ui()
        self._update_enabled_state()

    # ------------------------------------------------------------------
    # 界面搭建
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 4, 28, 20)
        root.setSpacing(10)

        root.addLayout(self._build_top_bar())
        root.addLayout(self._build_body(), 1)
        root.addWidget(self._build_timeline())

    def _build_top_bar(self) -> QHBoxLayout:
        top = QHBoxLayout()
        top.setSpacing(10)
        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        title_col.addWidget(make_label("像素工作室  /  PIXEL STUDIO", "eyebrow"))
        self.name_edit = QLineEdit()
        self.name_edit.setObjectName("projectNameEdit")
        self.name_edit.setMaxLength(24)
        self.name_edit.setPlaceholderText("给角色起个名字")
        self.name_edit.setFixedWidth(360)
        self.name_edit.setToolTip("点击修改角色名字，按回车确认")
        self.name_edit.editingFinished.connect(self._on_name_edited)
        title_col.addWidget(self.name_edit)
        top.addLayout(title_col)
        top.addSpacing(6)
        self.top_meta_label = make_label("", "small")
        top.addWidget(self.top_meta_label)
        top.addStretch(1)
        self.undo_button = _tiny_button("撤销", "撤销上一步（在画布上按 Ctrl+Z）", role="ghost")
        self.redo_button = _tiny_button("重做", "重做（Ctrl+Y 或 Ctrl+Shift+Z）", role="ghost")
        self.undo_button.clicked.connect(self.undo)
        self.redo_button.clicked.connect(self.redo)
        top.addWidget(self.undo_button)
        top.addWidget(self.redo_button)
        self.save_button = QPushButton("保存项目")
        self.save_button.setProperty("role", "mint")
        self.save_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_button.setToolTip("把当前修改保存到本地作品库")
        self.save_button.clicked.connect(lambda checked=False: self.saveRequested.emit())
        top.addWidget(self.save_button)
        self.export_button = QPushButton("导出作品  ▾")
        self.export_button.setProperty("role", "amberOutline")
        self.export_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_button.setToolTip("导出透明 PNG、GIF 动画、精灵图集或角色展示卡")
        self.export_button.clicked.connect(self._show_export_menu)
        top.addWidget(self.export_button)
        self.export_menu = QMenu(self)
        for key, text in (
            ("png", "当前帧 PNG  ·  透明背景原尺寸"),
            ("gif", "GIF 动画  ·  循环播放"),
            ("sheet", "精灵图集 PNG + JSON 元数据"),
            ("card", "角色展示卡 PNG  ·  960×640"),
        ):
            action = self.export_menu.addAction(text)
            action.triggered.connect(lambda checked=False, export_kind=key: self._export_with_dialog(export_kind))
            if key == "card":
                self.export_menu.addSeparator()
        return top

    def _build_body(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(self._build_tools_panel())
        row.addLayout(self._build_canvas_column(), 1)
        row.addWidget(self._build_inspector())
        return row

    def _build_tools_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("card")
        panel.setFixedWidth(96)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 13, 10, 13)
        layout.setSpacing(6)
        title = make_label("工具", "tiny")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        self.tool_group = QButtonGroup(self)
        self.tool_group.setExclusive(True)
        for tool, label, tip in (
            ("pencil", "铅笔", "铅笔：左键拖动，一格一格画上颜色"),
            ("eraser", "橡皮", "橡皮：把经过的像素擦成透明"),
            ("fill", "填充", "油漆桶：填满与点击处相连的同色区域"),
            ("eyedropper", "取色", "取色器：点击画面中的颜色作为画笔颜色"),
        ):
            button = QPushButton(label)
            button.setProperty("role", "tool")
            button.setCheckable(True)
            button.setChecked(tool == "pencil")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip(tip)
            button.setFixedHeight(39)
            button.clicked.connect(lambda checked=False, selected_tool=tool: self._set_tool(selected_tool))
            self.tool_group.addButton(button)
            self.tool_buttons[tool] = button
            layout.addWidget(button)
        layout.addSpacing(2)
        line = QFrame()
        line.setObjectName("hairline")
        layout.addWidget(line)
        self.symmetry_check = QCheckBox("左右对称")
        self.symmetry_check.setToolTip("开启后，在左边画一格，右边对称的位置也会一起画上")
        self.symmetry_check.toggled.connect(self._on_symmetry_toggled)
        layout.addWidget(self.symmetry_check)
        layout.addStretch(1)
        return panel

    def _build_canvas_column(self) -> QVBoxLayout:
        col = QVBoxLayout()
        col.setSpacing(8)
        head = QHBoxLayout()
        head.setContentsMargins(4, 0, 4, 0)
        head.setSpacing(6)
        self.frame_header_label = make_label("第 1 / 1 帧  ·  32×32", "body")
        head.addWidget(self.frame_header_label)
        head.addStretch(1)
        self.grid_check = QCheckBox("显示网格")
        self.grid_check.setChecked(True)
        self.grid_check.setToolTip("在画布上显示每一格的边界线")
        self.grid_check.toggled.connect(self._on_grid_toggled)
        head.addWidget(self.grid_check)
        head.addSpacing(8)
        zoom_out = _square_button("-", "缩小画布")
        self.zoom_label = make_label("×14", "small")
        self.zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.zoom_label.setFixedWidth(42)
        zoom_in = _square_button("+", "放大画布")
        zoom_fit = _tiny_button("适应", "回到最适合当前画布的显示比例", role="outline")
        zoom_fit.setFixedHeight(28)
        zoom_out.clicked.connect(lambda: self._zoom_by(-1))
        zoom_in.clicked.connect(lambda: self._zoom_by(1))
        zoom_fit.clicked.connect(self._zoom_fit)
        head.addWidget(zoom_out)
        head.addWidget(self.zoom_label)
        head.addWidget(zoom_in)
        head.addWidget(zoom_fit)
        col.addLayout(head)

        self.stage = QFrame()
        self.stage.setObjectName("stage")
        stage_layout = QVBoxLayout(self.stage)
        stage_layout.setContentsMargins(8, 8, 8, 8)
        self.canvas = PixelCanvas()
        self.canvas_scroll = QScrollArea()
        self.canvas_scroll.setWidgetResizable(False)
        self.canvas_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.canvas_scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.canvas_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.canvas_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.canvas_scroll.setWidget(self.canvas)
        stage_layout.addWidget(self.canvas_scroll)
        col.addWidget(self.stage, 1)
        self.canvas_hint = make_label("左键拖动绘制  ·  右侧换颜色  ·  点画布后 Ctrl+Z 撤销，Ctrl+Y 重做", "tiny")
        self.canvas_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        col.addWidget(self.canvas_hint)
        self.canvas.zoomChanged.connect(self._on_zoom_changed)
        self.canvas.colorPicked.connect(self._on_color_picked)
        self.canvas.aboutToEdit.connect(self._on_about_to_edit)
        self.canvas.documentEdited.connect(self._on_canvas_edited)
        self.canvas.undoRequested.connect(self.undo)
        self.canvas.redoRequested.connect(self.redo)
        return col

    def _build_inspector(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("card")
        panel.setFixedWidth(258)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 15, 16, 14)
        layout.setSpacing(8)
        layout.addWidget(make_label("调色板", "sectionTitle"))
        self.palette_name_label = make_label("薄荷汽水", "accent")
        self.palette_name_label.setStyleSheet("font-size: 13px; font-weight: 700; color: #FFC65C; background: transparent;")
        self.palette_mood_label = make_label("", "small")
        self.palette_mood_label.setWordWrap(True)
        layout.addWidget(self.palette_name_label)
        layout.addWidget(self.palette_mood_label)
        self.swatch_grid = QGridLayout()
        self.swatch_grid.setHorizontalSpacing(7)
        self.swatch_grid.setVerticalSpacing(7)
        layout.addLayout(self.swatch_grid)
        layout.addSpacing(2)
        current_row = QHBoxLayout()
        current_row.setSpacing(8)
        self.color_preview = QLabel()
        self.color_preview.setFixedSize(30, 30)
        self.color_preview.setStyleSheet("background-color: #FF9568; border-radius: 9px; border: 2px solid #F3ECDD;")
        current_row.addWidget(self.color_preview)
        color_text_col = QVBoxLayout()
        color_text_col.setSpacing(0)
        color_text_col.addWidget(make_label("当前画笔颜色", "tiny"))
        self.color_hex_label = QLabel("#FF9568")
        self.color_hex_label.setStyleSheet("font-family: Consolas, 'Courier New', monospace; font-size: 12px; font-weight: 700; color: #DDE6F2; background: transparent;")
        color_text_col.addWidget(self.color_hex_label)
        current_row.addLayout(color_text_col, 1)
        layout.addLayout(current_row)
        self.custom_color_button = QPushButton("自定义颜色…")
        self.custom_color_button.setProperty("role", "outline")
        self.custom_color_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.custom_color_button.setToolTip("打开颜色选择器，挑选任意画笔颜色")
        self.custom_color_button.clicked.connect(self._pick_custom_color)
        layout.addWidget(self.custom_color_button)
        separator = QFrame()
        separator.setObjectName("hairline")
        layout.addWidget(separator)
        layout.addWidget(make_label("角色档案", "sectionTitle"))
        self.info_species = self._add_info_row(layout, "物种")
        self.info_seed = self._add_info_row(layout, "种子")
        self.info_palette = self._add_info_row(layout, "色盘")
        self.info_frames = self._add_info_row(layout, "动画")
        self.info_canvas = self._add_info_row(layout, "画布")
        tip = QLabel("小贴士\n先用铅笔或橡皮修一帧，再点时间线的“复制帧”，只改眼睛或围巾，就能做出一段小动画。")
        tip.setWordWrap(True)
        tip.setStyleSheet(
            "font-size: 11px; color: #A7B7C9; background-color: rgba(123, 224, 195, 0.06);"
            "border: 1px solid rgba(123, 224, 195, 0.13); border-radius: 12px; padding: 10px 11px; line-height: 150%;"
        )
        layout.addSpacing(2)
        layout.addWidget(tip)
        layout.addStretch(1)
        return panel

    def _add_info_row(self, layout: QVBoxLayout, title: str) -> QLabel:
        row = QHBoxLayout()
        row.setSpacing(8)
        label = make_label(title, "small")
        label.setFixedWidth(38)
        value = QLabel("—")
        value.setStyleSheet("font-size: 12px; font-weight: 600; color: #E0E8F2; background: transparent;")
        value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        row.addWidget(label)
        row.addWidget(value, 1)
        layout.addLayout(row)
        return value

    def _build_timeline(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("timelinePanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(15, 10, 15, 10)
        layout.setSpacing(7)

        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(make_label("动画时间线", "sectionTitle"))
        self.timeline_meta_label = make_label("", "small")
        header.addWidget(self.timeline_meta_label)
        header.addStretch(1)
        self.onion_check = QCheckBox("洋葱皮")
        self.onion_check.setToolTip("在当前帧下面淡淡显示上一帧，方便对照动作")
        self.onion_check.setChecked(False)
        self.onion_check.toggled.connect(self._on_onion_toggled)
        header.addWidget(self.onion_check)
        header.addSpacing(8)
        self.play_button = QPushButton("▶ 播放预览")
        self.play_button.setProperty("role", "outline")
        self.play_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.play_button.setToolTip("循环播放时间线里的所有帧")
        self.play_button.clicked.connect(self.toggle_playback)
        header.addWidget(self.play_button)
        header.addSpacing(10)
        header.addWidget(make_label("帧率", "small"))
        self.fps_minus_button = _square_button("-", "减一帧/秒")
        self.fps_spin = QSpinBox()
        self.fps_spin.setRange(1, 24)
        self.fps_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.fps_spin.setReadOnly(True)
        self.fps_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.fps_spin.setFixedWidth(40)
        self.fps_spin.setFixedHeight(28)
        self.fps_spin.setToolTip("每秒播放多少帧，范围 1–24")
        self.fps_plus_button = _square_button("+", "加一帧/秒")
        self.fps_minus_button.clicked.connect(lambda: self._change_fps(-1))
        self.fps_plus_button.clicked.connect(lambda: self._change_fps(1))
        header.addWidget(self.fps_minus_button)
        header.addWidget(self.fps_spin)
        header.addWidget(self.fps_plus_button)
        header.addWidget(make_label("FPS", "small"))
        layout.addLayout(header)

        row = QHBoxLayout()
        row.setSpacing(12)
        self.timeline_scroll = QScrollArea()
        self.timeline_scroll.setWidgetResizable(True)
        self.timeline_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.timeline_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.timeline_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.timeline_scroll.setFixedHeight(101)
        timeline_content = QWidget()
        timeline_content.setStyleSheet("background: transparent;")
        self.timeline_layout = QHBoxLayout(timeline_content)
        self.timeline_layout.setContentsMargins(1, 1, 1, 1)
        self.timeline_layout.setSpacing(7)
        self.timeline_layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.timeline_scroll.setWidget(timeline_content)
        row.addWidget(self.timeline_scroll, 1)

        actions_grid = QGridLayout()
        actions_grid.setHorizontalSpacing(6)
        actions_grid.setVerticalSpacing(5)
        self.add_frame_button = _tiny_button("+ 新帧", "在当前帧后添加一个透明的新帧")
        self.duplicate_frame_button = _tiny_button("复制帧", "复制当前帧，适合在副本上修改做下一帧")
        self.delete_frame_button = _tiny_button("删除帧", "删除当前帧（至少保留一帧，可撤销）", role="danger")
        self.move_left_button = _tiny_button("← 前移", "把当前帧向左移一位")
        self.move_right_button = _tiny_button("后移 →", "把当前帧向右移一位")
        self.preset_button = _tiny_button("动作模板 ▾", "用当前帧生成一段弹跳、摇摆或呼吸的小动画")
        self.add_frame_button.clicked.connect(lambda: self.add_frame(duplicate=False))
        self.duplicate_frame_button.clicked.connect(lambda: self.add_frame(duplicate=True))
        self.delete_frame_button.clicked.connect(self.delete_current_frame)
        self.move_left_button.clicked.connect(lambda: self.move_frame(-1))
        self.move_right_button.clicked.connect(lambda: self.move_frame(1))
        self.preset_button.clicked.connect(self._show_preset_menu)
        buttons = [
            self.add_frame_button,
            self.duplicate_frame_button,
            self.delete_frame_button,
            self.move_left_button,
            self.move_right_button,
            self.preset_button,
        ]
        for index, button in enumerate(buttons):
            button.setMinimumHeight(29)
            actions_grid.addWidget(button, index // 3, index % 3)
        row.addLayout(actions_grid)
        layout.addLayout(row)
        self.preset_menu = QMenu(self)
        for key, label in ANIMATION_PRESETS:
            explanation = {"bounce": "轻轻跳起来再落下", "sway": "左右晃一晃", "breathe": "缓缓地吸气呼气"}[key]
            action = self.preset_menu.addAction(f"{label}  ·  {explanation}")
            action.triggered.connect(lambda checked=False, preset=key: self.apply_preset(preset))
        return panel

    # ------------------------------------------------------------------
    # 文档装载与界面同步
    # ------------------------------------------------------------------

    @property
    def document(self) -> PixelDocument | None:
        return self.doc

    def load_document(self, doc: PixelDocument) -> None:
        self.stop_playback()
        self._loading = True
        try:
            self.doc = doc
            self.palette = get_palette(doc.palette)
            self.current_color = self.palette.accent
            self.canvas.set_document(doc)
            self.canvas.set_tool("pencil")
            self.canvas.set_symmetry(False)
            self.canvas.set_show_grid(True)
            self.canvas.set_onion_skin(False)
            self.canvas.set_color(self.current_color)
            for tool, button in self.tool_buttons.items():
                button.setChecked(tool == "pencil")
            self.symmetry_check.setChecked(False)
            self.grid_check.setChecked(True)
            self.onion_check.setChecked(False)
            self.name_edit.blockSignals(True)
            self.name_edit.setText(doc.name)
            self.name_edit.blockSignals(False)
            self.fps_spin.setValue(doc.fps)
            self.canvas.zoom = self.canvas.fit_zoom()
            self.canvas._apply_size()
            self.canvas.update()
            self.zoom_label.setText(f"×{self.canvas.zoom}")
            self._rebuild_palette()
            self._rebuild_timeline()
            self._sync_document_labels()
            self._update_history_buttons()
            self._update_enabled_state()
            QTimer.singleShot(0, self._scroll_timeline_to_current)
            QTimer.singleShot(0, self._center_canvas_scroll)
        finally:
            self._loading = False

    def _rebuild_palette(self) -> None:
        while self.swatch_grid.count():
            item = self.swatch_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self.swatch_buttons = []
        for index, (role, color) in enumerate(zip(ROLE_LABELS.keys(), self.palette.swatches)):
            button = QPushButton()
            button.setProperty("role", "swatch")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFixedSize(40, 30)
            button.setToolTip(f"{ROLE_LABELS[role]}  ·  {color}\n点击选用这个颜色")
            button.setStyleSheet(f"QPushButton {{ background-color: {color}; }}")
            button.clicked.connect(lambda checked=False, picked=color: self.set_color(picked))
            self.swatch_grid.addWidget(button, index // 4, index % 4)
            self.swatch_buttons.append((color, button))
        self.palette_name_label.setText(self.palette.name)
        self.palette_mood_label.setText(self.palette.mood)
        self.palette_mood_label.setToolTip(f"{self.palette.name}：{self.palette.mood}")
        self._sync_color_ui()

    def _sync_color_ui(self) -> None:
        upper = self.current_color.upper()
        self.color_preview.setStyleSheet(f"background-color: {upper}; border-radius: 9px; border: 2px solid #F3ECDD;")
        self.color_hex_label.setText(upper)
        for color, button in self.swatch_buttons:
            selected = color.upper() == upper
            button.setProperty("selected", "true" if selected else "false")
            repolish(button)

    def _sync_document_labels(self) -> None:
        doc = self.doc
        if doc is None:
            self.top_meta_label.setText("")
            self.frame_header_label.setText("还没有打开角色")
            self.timeline_meta_label.setText("")
            return
        species = SPECIES_BY_ID.get(doc.species)
        species_name = species.name if species else doc.species
        self.top_meta_label.setText(f"{species_name}  ·  {self.palette.name}  ·  {doc.width}×{doc.height}")
        self.info_species.setText(species_name)
        self.info_seed.setText(f"#{doc.seed:06d}")
        self.info_palette.setText(self.palette.name)
        self.info_canvas.setText(f"{doc.width}×{doc.height} px")
        self._sync_frame_labels()
        self._sync_frame_selection()

    def _sync_frame_labels(self) -> None:
        doc = self.doc
        if doc is None:
            return
        self.frame_header_label.setText(f"第 {doc.current_frame + 1} / {len(doc.frames)} 帧  ·  {doc.width}×{doc.height}")
        self.timeline_meta_label.setText(f"{len(doc.frames)} 帧  ·  每秒 {doc.fps} 帧")
        self.info_frames.setText(f"{len(doc.frames)} 帧  ·  {doc.fps} FPS")

    def _sync_frame_selection(self) -> None:
        if self.doc is None:
            return
        for index, thumb in enumerate(self.frame_thumbs):
            thumb.set_selected(index == self.doc.current_frame)
        self._sync_frame_labels()

    def _scroll_timeline_to_current(self) -> None:
        if self.doc is not None and 0 <= self.doc.current_frame < len(self.frame_thumbs):
            self.timeline_scroll.ensureWidgetVisible(self.frame_thumbs[self.doc.current_frame], 30, 0)

    def _center_canvas_scroll(self) -> None:
        # 小画布居中显示；大画布交给滚动条。
        hbar = self.canvas_scroll.horizontalScrollBar()
        vbar = self.canvas_scroll.verticalScrollBar()
        if self.canvas.width() <= self.canvas_scroll.viewport().width():
            hbar.setValue((self.canvas.width() - self.canvas_scroll.viewport().width()) // 2)
        else:
            hbar.setValue((self.canvas.width() - self.canvas_scroll.viewport().width()) // 2)
        vbar.setValue(max(0, (self.canvas.height() - self.canvas_scroll.viewport().height()) // 2))

    def _rebuild_timeline(self) -> None:
        while self.timeline_layout.count():
            item = self.timeline_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self.frame_thumbs = []
        if self.doc is None:
            return
        for index, frame in enumerate(self.doc.frames):
            thumb = FrameThumb(index, frame)
            thumb.clicked.connect(self.select_frame)
            self.frame_thumbs.append(thumb)
            self.timeline_layout.addWidget(thumb)
        self.timeline_layout.addStretch(1)
        self._sync_frame_selection()

    def _update_history_buttons(self) -> None:
        doc = self.doc
        self.undo_button.setEnabled(bool(doc and doc.can_undo))
        self.redo_button.setEnabled(bool(doc and doc.can_redo))
        self.undo_button.setToolTip(f"撤销：{doc.undo_label}" if doc and doc.can_undo else "没有可以撤销的操作")
        self.redo_button.setToolTip(f"重做：{doc.redo_label}" if doc and doc.can_redo else "没有可以重做的操作")

    def _update_enabled_state(self) -> None:
        doc = self.doc
        active = doc is not None
        for widget in (
            self.save_button,
            self.export_button,
            self.custom_color_button,
            self.play_button,
            self.onion_check,
        ):
            widget.setEnabled(active)
        self._update_history_buttons()
        if not active:
            for widget in (
                self.add_frame_button,
                self.duplicate_frame_button,
                self.delete_frame_button,
                self.move_left_button,
                self.move_right_button,
                self.preset_button,
                self.fps_minus_button,
                self.fps_plus_button,
            ):
                widget.setEnabled(False)
            return
        frame_count = len(doc.frames)
        self.add_frame_button.setEnabled(frame_count < MAX_FRAMES)
        self.duplicate_frame_button.setEnabled(frame_count < MAX_FRAMES)
        self.delete_frame_button.setEnabled(frame_count > 1)
        self.move_left_button.setEnabled(doc.current_frame > 0)
        self.move_right_button.setEnabled(doc.current_frame < frame_count - 1)
        self.preset_button.setEnabled(True)
        self.fps_minus_button.setEnabled(doc.fps > 1)
        self.fps_plus_button.setEnabled(doc.fps < 24)

    def _refresh_after_change(self, *, rebuild_timeline: bool = True) -> None:
        if self.doc is None:
            return
        if rebuild_timeline:
            self._rebuild_timeline()
        else:
            self._sync_frame_selection()
        self.canvas.update()
        self._sync_document_labels()
        self._update_history_buttons()
        self._update_enabled_state()

    def set_saved_state(self, dirty: bool) -> None:
        if dirty:
            self.save_button.setText("保存修改")
        else:
            self.save_button.setText("已保存 · 保存")
        self.save_button.setToolTip("有改动，记得保存" if dirty else "当前内容已保存到本地作品库")

    def _on_name_edited(self) -> None:
        if self._loading or self.doc is None:
            return
        value = self.name_edit.text().strip()
        if not value:
            self.name_edit.setText(self.doc.name)
            return
        if value != self.doc.name:
            self.doc.name = value
            self.edited.emit()

    # ------------------------------------------------------------------
    # 工具与颜色
    # ------------------------------------------------------------------

    def _set_tool(self, tool: str) -> None:
        self.canvas.set_tool(tool)
        button = self.tool_buttons.get(tool)
        if button is not None and not button.isChecked():
            button.setChecked(True)
        tips = {
            "pencil": "铅笔：左键拖动，一格一格画上颜色",
            "eraser": "橡皮：把经过的像素擦成透明",
            "fill": "油漆桶：填满与点击处相连的同色区域",
            "eyedropper": "取色器：点击画面中的颜色作为画笔颜色",
        }
        self.canvas_hint.setText(f"{tips.get(tool, '')}  ·  右侧换颜色  ·  Ctrl+Z 撤销")

    def set_color(self, color: str) -> None:
        self.current_color = color.upper()
        self.canvas.set_color(self.current_color)
        self._sync_color_ui()

    def _on_color_picked(self, color: object) -> None:
        if isinstance(color, str) and color:
            self.set_color(color)
            self.notify.emit(f"已吸取颜色 {color.upper()}", "info")
        else:
            self.notify.emit("那是透明的像素，用橡皮就可以擦出来。", "info")

    def _pick_custom_color(self) -> None:
        picked = QColorDialog.getColor(QColor(self.current_color), self, "选择画笔颜色")
        if picked.isValid():
            self.set_color(picked.name())

    def _on_symmetry_toggled(self, checked: bool) -> None:
        self.canvas.set_symmetry(checked)
        if self.doc is not None and not self._loading:
            self.notify.emit("左右对称绘制已开启" if checked else "左右对称绘制已关闭", "info")

    def _on_grid_toggled(self, checked: bool) -> None:
        self.canvas.set_show_grid(checked)

    def _on_onion_toggled(self, checked: bool) -> None:
        self.canvas.set_onion_skin(checked)
        if checked and self.doc is not None and len(self.doc.frames) < 2 and not self._loading:
            self.notify.emit("多出一帧之后，洋葱皮就能看到上一帧啦。", "info")

    def _zoom_by(self, delta: int) -> None:
        self.canvas.set_zoom(self.canvas.zoom + delta)

    def _zoom_fit(self) -> None:
        self.canvas.set_zoom(self.canvas.fit_zoom())
        QTimer.singleShot(0, self._center_canvas_scroll)

    def _on_zoom_changed(self, zoom: int) -> None:
        self.zoom_label.setText(f"×{zoom}")
        QTimer.singleShot(0, self._center_canvas_scroll)

    # ------------------------------------------------------------------
    # 编辑、撤销与保存
    # ------------------------------------------------------------------

    def _on_about_to_edit(self) -> None:
        if self.playing:
            self.stop_playback()

    def _on_canvas_edited(self) -> None:
        if self.doc is None:
            return
        self._rebuild_timeline()
        self._sync_document_labels()
        self._update_history_buttons()
        self.edited.emit()

    def undo(self) -> None:
        if self.doc is None:
            return
        self.stop_playback()
        if self.doc.undo():
            if self.doc.current_frame >= len(self.doc.frames):
                self.doc.current_frame = len(self.doc.frames) - 1
            self._refresh_after_change()
            self.edited.emit()

    def redo(self) -> None:
        if self.doc is None:
            return
        self.stop_playback()
        if self.doc.redo():
            if self.doc.current_frame >= len(self.doc.frames):
                self.doc.current_frame = len(self.doc.frames) - 1
            self._refresh_after_change()
            self.edited.emit()

    # ------------------------------------------------------------------
    # 时间线与动画
    # ------------------------------------------------------------------

    def select_frame(self, index: int) -> None:
        if self.doc is None:
            return
        self.stop_playback()
        if self.doc.select_frame(index):
            self.canvas.update()
            self._sync_frame_selection()
            self._update_enabled_state()
            self._scroll_timeline_to_current()

    def add_frame(self, *, duplicate: bool = False) -> None:
        if self.doc is None:
            return
        self.stop_playback()
        result = self.doc.add_frame(duplicate=duplicate)
        if result is None:
            self.notify.emit(f"最多支持 {MAX_FRAMES} 帧，先精简一下动画吧。", "info")
            return
        self._refresh_after_change()
        self._scroll_timeline_to_current()
        self.edited.emit()
        self.notify.emit("已复制当前帧，试着改一点点吧。" if duplicate else "已添加一个透明新帧。", "success")

    def delete_current_frame(self) -> None:
        if self.doc is None:
            return
        if len(self.doc.frames) <= 1:
            self.notify.emit("至少要保留一帧，不能删除最后一个。", "info")
            return
        self.stop_playback()
        if self.doc.delete_frame():
            self._refresh_after_change()
            self.edited.emit()
            self.notify.emit("已删除当前帧，Ctrl+Z 可以找回。", "info")

    def move_frame(self, direction: int) -> None:
        if self.doc is None:
            return
        self.stop_playback()
        if self.doc.move_frame(direction):
            self._refresh_after_change()
            self._scroll_timeline_to_current()
            self.edited.emit()

    def _change_fps(self, delta: int) -> None:
        if self.doc is None:
            return
        new_value = self.doc.fps + delta
        if self.doc.set_fps(new_value):
            self.fps_spin.setValue(self.doc.fps)
            self._sync_frame_labels()
            if self.playing:
                self._play_timer.setInterval(max(30, 1000 // self.doc.fps))
            self._update_enabled_state()
            self.edited.emit()

    def _show_preset_menu(self) -> None:
        if self.doc is None:
            return
        self.preset_menu.popup(self.preset_button.mapToGlobal(QPoint(0, self.preset_button.height() + 4)))

    def apply_preset(self, preset: str, *, confirm: bool = True) -> None:
        if self.doc is None or preset not in ANIMATION_LABELS:
            return
        if confirm and len(self.doc.frames) > 1:
            answer = QMessageBox.question(
                self,
                "使用动作模板",
                f"这会把当前帧变成一段「{ANIMATION_LABELS[preset]}」动画，并替换时间线上现有的 {len(self.doc.frames)} 帧。\n"
                "原来的动画可以用撤销找回，要继续吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.stop_playback()
        frames = build_animation_frames(self.doc.current.copy(), preset)
        label = f"动作模板：{ANIMATION_LABELS[preset]}"
        if self.doc.replace_animation_frames(frames, label):
            self._refresh_after_change()
            self.edited.emit()
            self.notify.emit(f"已把当前帧变成「{ANIMATION_LABELS[preset]}」动画，共 {len(frames)} 帧。点播放看看吧。", "success")

    def toggle_playback(self) -> None:
        if self.doc is None:
            return
        if self.playing:
            self.stop_playback()
            return
        if len(self.doc.frames) < 2:
            self.notify.emit("先复制或添加几帧，再播放预览吧。", "info")
            return
        self.playing = True
        self.canvas.set_playing(True)
        self.play_button.setText("■ 暂停预览")
        self.canvas.setFocus()
        self._play_timer.start(max(30, 1000 // self.doc.fps))

    def stop_playback(self) -> None:
        if self._play_timer.isActive():
            self._play_timer.stop()
        if not self.playing:
            return
        self.playing = False
        self.canvas.set_playing(False)
        self.play_button.setText("▶ 播放预览")
        if self.doc is not None:
            self._sync_frame_selection()
            self._update_enabled_state()
            self._scroll_timeline_to_current()

    def _advance_playback(self) -> None:
        if self.doc is None or not self.playing:
            return
        next_index = (self.doc.current_frame + 1) % len(self.doc.frames)
        self.doc.select_frame(next_index)
        self.canvas.update()
        for index, thumb in enumerate(self.frame_thumbs):
            thumb.set_selected(index == next_index)
        self._sync_frame_labels()
        self._update_enabled_state()
        self._scroll_timeline_to_current()

    # ------------------------------------------------------------------
    # 导出
    # ------------------------------------------------------------------

    def _show_export_menu(self) -> None:
        if self.doc is None:
            return
        self.export_menu.popup(self.export_button.mapToGlobal(QPoint(0, self.export_button.height() + 6)))

    def _export_with_dialog(self, kind: str) -> None:
        if self.doc is None:
            return
        specs = {
            "png": ("导出当前帧 PNG", "_当前帧.png", "PNG 图片 (*.png)"),
            "gif": ("导出 GIF 动画", "_动画.gif", "GIF 动画 (*.gif)"),
            "sheet": ("导出精灵图集", "_精灵图集.png", "PNG 图片 (*.png)"),
            "card": ("导出角色展示卡", "_角色卡.png", "PNG 图片 (*.png)"),
        }
        if kind not in specs:
            return
        title, suffix, file_filter = specs[kind]
        try:
            folder = default_export_dir()
            folder.mkdir(parents=True, exist_ok=True)
        except OSError:
            folder = Path.home()
        suggested = folder / f"{sanitize_filename(self.doc.name)}{suffix}"
        path, _ = QFileDialog.getSaveFileName(self, title, str(suggested), file_filter)
        if not path:
            return
        target = Path(path)
        required_suffix = ".gif" if kind == "gif" else ".png"
        if target.suffix.lower() != required_suffix:
            target = target.with_suffix(required_suffix)
        self.export_to(kind, target)

    def export_to(self, kind: str, path: str | Path) -> Path | None:
        """无对话框导出，方便脚本与自动测试调用。"""
        if self.doc is None:
            return None
        target = Path(path)
        try:
            if kind == "png":
                result = export_frame_png(self.doc.current, target)
            elif kind == "gif":
                result = export_gif(self.doc.frames, self.doc.fps, target)
            elif kind == "sheet":
                meta = export_spritesheet(self.doc.frames, self.doc.fps, target, name=self.doc.name)
                result = meta["sheet"]
            elif kind == "card":
                result = export_character_card(self.doc, target)
            else:
                return None
        except (OSError, ValueError) as exc:
            self.notify.emit(f"导出没有成功：{exc}", "error")
            return None
        self.notify.emit(f"已导出：{result.name}", "success")
        return result


__all__ = ["StudioPage"]
