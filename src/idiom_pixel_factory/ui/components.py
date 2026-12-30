"""可复用界面组件：像素画布、像素预览、候选卡、物种卡、帧缩略图等。"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QKeyEvent, QMouseEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..core.generator import ACCESSORY_LABELS, GeneratedCharacter, Species
from ..core.imaging import frame_rgba_bytes
from ..core.models import PixelDocument, PixelFrame, normalize_color
from ..core.projects import ProjectSummary
from ..core.palettes import get_palette
from .theme import (
    ACCENT,
    BORDER,
    BORDER_BRIGHT,
    CHECKER_DARK,
    CHECKER_LIGHT,
    MUTED,
    PANEL,
    repolish,
)


def make_label(text: str = "", role: str | None = None, parent: QWidget | None = None) -> QLabel:
    label = QLabel(text, parent)
    if role:
        label.setProperty("role", role)
    return label


def qimage_from_frame(frame: PixelFrame) -> QImage:
    raw = frame_rgba_bytes(frame)
    image = QImage(raw, frame.width, frame.height, frame.width * 4, QImage.Format.Format_RGBA8888)
    return image.copy()


def _rounded_path(rect: QRectF, radius: float) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    return path


def _draw_checkerboard(
    painter: QPainter,
    rect: QRectF,
    tile: int,
    dark: QColor,
    light: QColor,
) -> None:
    """在指定矩形里铺满双色棋盘格，用像素风表示透明背景。"""
    painter.save()
    painter.setClipRect(rect)
    tile = max(4, tile)
    cols = int(rect.width() // tile) + 2
    rows = int(rect.height() // tile) + 2
    for row in range(rows):
        y = rect.top() + row * tile
        h = min(tile, rect.bottom() - y)
        if h <= 0:
            break
        for col in range(cols):
            x = rect.left() + col * tile
            w = min(tile, rect.right() - x)
            if w <= 0:
                break
            painter.fillRect(QRectF(x, y, w, h), dark if (row + col) % 2 == 0 else light)
    painter.restore()


class SpriteView(QWidget):
    """以最近邻方式绘制像素角色预览，支持棋盘格透明背景和圆角。"""

    def __init__(
        self,
        frame: PixelFrame | None = None,
        *,
        target_pixels: int = 128,
        padding: int = 6,
        radius: int = 12,
        dark: str = CHECKER_DARK,
        light: str = CHECKER_LIGHT,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._frame: PixelFrame | None = None
        self._target = target_pixels
        self._padding = padding
        self._radius = radius
        self._dark = dark
        self._light = light
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        if frame is not None:
            self.set_frame(frame)
        else:
            self.setFixedSize(target_pixels + padding * 2, target_pixels + padding * 2)

    def set_frame(self, frame: PixelFrame) -> None:
        self._frame = frame
        scale = max(1, self._target // max(frame.width, frame.height))
        self._scale = scale
        self.setFixedSize(frame.width * scale + self._padding * 2, frame.height * scale + self._padding * 2)
        self.update()

    def sizeHint(self) -> QSize:
        return self.size()

    def paintEvent(self, event: QEvent) -> None:  # noqa: N802 - Qt naming
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        panel = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = _rounded_path(panel, self._radius)
        painter.fillPath(path, QColor(CHECKER_DARK))
        painter.save()
        painter.setClipPath(path)
        inner = panel.adjusted(1, 1, -1, -1)
        _draw_checkerboard(painter, inner, max(6, int(panel.width() / 15)), QColor(self._dark), QColor(self._light))
        if self._frame is not None:
            image = qimage_from_frame(self._frame)
            w = self._frame.width * self._scale
            h = self._frame.height * self._scale
            target = QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
            painter.drawImage(target, image, QRectF(0, 0, image.width(), image.height()))
        painter.restore()
        painter.setPen(QPen(QColor("#2B4059"), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
        painter.end()


def _line_cells(start: tuple[int, int], end: tuple[int, int]) -> list[tuple[int, int]]:
    """Bresenham 直线：鼠标快速拖动时也不漏掉中间的像素格。"""
    x0, y0 = start
    x1, y1 = end
    cells: list[tuple[int, int]] = []
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    error = dx + dy
    while True:
        cells.append((x0, y0))
        if x0 == x1 and y0 == y1:
            break
        doubled = 2 * error
        if doubled >= dy:
            error += dy
            x0 += sx
        if doubled <= dx:
            error += dx
            y0 += sy
    return cells


class PixelCanvas(QWidget):
    """可绘制像素的编辑画布：铅笔、橡皮、填充、取色、洋葱皮和网格都在这里实现。"""

    aboutToEdit = Signal()
    documentEdited = Signal()
    colorPicked = Signal(object)
    undoRequested = Signal()
    redoRequested = Signal()
    zoomChanged = Signal(int)

    MARGIN = 12
    MIN_ZOOM = 3
    MAX_ZOOM = 32

    TOOL_CURSOR = {
        "pencil": Qt.CursorShape.CrossCursor,
        "eraser": Qt.CursorShape.CrossCursor,
        "fill": Qt.CursorShape.CrossCursor,
        "eyedropper": Qt.CursorShape.PointingHandCursor,
    }

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.doc: PixelDocument | None = None
        self.zoom = 14
        self.tool = "pencil"
        self.color = "#FF9568"
        self.symmetry = False
        self.show_grid = True
        self.onion_skin = False
        self.playing = False
        self._drawing = False
        self._stroke_changed = False
        self._last_cell: tuple[int, int] | None = None
        self._stroke_label = "铅笔"
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(False)
        self.setFixedSize(440, 440)
        self.setToolTip("左键拖动即可绘制像素；点击画布后可以使用 Ctrl+Z 撤销、Ctrl+Y 重做")

    # ---------- 设置 ----------

    def set_document(self, doc: PixelDocument) -> None:
        self.doc = doc
        self._drawing = False
        self._stroke_changed = False
        self._last_cell = None
        self._apply_size()
        self.update()

    def set_zoom(self, zoom: int) -> None:
        value = max(self.MIN_ZOOM, min(self.MAX_ZOOM, int(zoom)))
        if value == self.zoom:
            return
        self.zoom = value
        self._apply_size()
        self.zoomChanged.emit(self.zoom)
        self.update()

    def fit_zoom(self) -> int:
        if self.doc is None:
            return 14
        if self.doc.width <= 16:
            return 24
        if self.doc.width <= 32:
            return 14
        return 7

    def _apply_size(self) -> None:
        if self.doc is not None:
            self.setFixedSize(self.doc.width * self.zoom + 2 * self.MARGIN, self.doc.height * self.zoom + 2 * self.MARGIN)

    def set_tool(self, tool: str) -> None:
        if tool in self.TOOL_CURSOR:
            self.tool = tool
            self.setCursor(self.TOOL_CURSOR[tool])

    def set_color(self, color: str) -> None:
        self.color = normalize_color(color) or self.color

    def set_symmetry(self, enabled: bool) -> None:
        self.symmetry = bool(enabled)

    def set_show_grid(self, enabled: bool) -> None:
        self.show_grid = bool(enabled)
        self.update()

    def set_onion_skin(self, enabled: bool) -> None:
        self.onion_skin = bool(enabled)
        self.update()

    def set_playing(self, playing: bool) -> None:
        self.playing = bool(playing)
        self.update()

    # ---------- 坐标与绘制 ----------

    def _canvas_rect(self) -> QRectF:
        if self.doc is None:
            return QRectF(self.MARGIN, self.MARGIN, 400, 400)
        return QRectF(self.MARGIN, self.MARGIN, self.doc.width * self.zoom, self.doc.height * self.zoom)

    def _cell_at(self, position: QPointF) -> tuple[int, int] | None:
        if self.doc is None:
            return None
        x = int((position.x() - self.MARGIN) // self.zoom)
        y = int((position.y() - self.MARGIN) // self.zoom)
        if 0 <= x < self.doc.width and 0 <= y < self.doc.height:
            return x, y
        return None

    def paintEvent(self, event: QEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        widget_rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        outer_path = _rounded_path(widget_rect, 18)
        painter.fillPath(outer_path, QColor("#0C1725"))
        painter.setPen(QPen(QColor("#203650"), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(outer_path)
        if self.doc is None:
            painter.end()
            return

        rect = self._canvas_rect()
        painter.save()
        painter.setClipRect(rect)
        _draw_checkerboard(painter, rect, max(8, self.zoom // 2), QColor("#132135"), QColor("#182A40"))
        image = qimage_from_frame(self.doc.current)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        source = QRectF(0, 0, image.width(), image.height())

        # 洋葱皮：淡淡地叠在上一帧上，帮助观察动作的前后变化。
        if self.onion_skin and not self.playing and len(self.doc.frames) > 1:
            previous = self.doc.frames[(self.doc.current_frame - 1) % len(self.doc.frames)]
            painter.save()
            painter.setOpacity(0.28)
            painter.drawImage(rect, qimage_from_frame(previous), source)
            painter.restore()

        painter.drawImage(rect, image, source)

        if self.show_grid and self.zoom >= 8:
            grid_pen = QPen(QColor(255, 255, 255, 19))
            grid_pen.setWidthF(1)
            painter.setPen(grid_pen)
            for col in range(self.doc.width + 1):
                x = rect.left() + col * self.zoom
                painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            for row in range(self.doc.height + 1):
                y = rect.top() + row * self.zoom
                painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
        painter.restore()

        # 画布外框
        painter.setPen(QPen(QColor("#3A5474"), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(rect)
        painter.end()

    # ---------- 鼠标编辑 ----------

    def _will_change(self, cell: tuple[int, int], color: str | None) -> bool:
        if self.doc is None:
            return False
        x, y = cell
        wanted = normalize_color(color)
        if self.doc.get_pixel(x, y) != wanted:
            return True
        return self.symmetry and self.doc.get_pixel(self.doc.width - 1 - x, y) != wanted

    def _paint_stroke(self, cell: tuple[int, int], color: str | None) -> None:
        if self.doc is None:
            return
        x, y = cell
        self.doc.paint_stroke_cell(x, y, color, mirror=self.symmetry)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton or self.doc is None:
            super().mousePressEvent(event)
            return
        pos = event.position()
        cell = self._cell_at(pos)
        if cell is None:
            return
        self.setFocus()
        if self.tool == "eyedropper":
            self.colorPicked.emit(self.doc.get_pixel(*cell))
            return

        self.aboutToEdit.emit()
        if self.tool == "fill":
            if self.doc.flood_fill(cell[0], cell[1], self.color):
                self.documentEdited.emit()
                self.update()
            return

        if self.tool not in {"pencil", "eraser"}:
            return
        color = self.color if self.tool == "pencil" else None
        self._drawing = True
        self._stroke_changed = False
        self._stroke_label = "铅笔" if self.tool == "pencil" else "橡皮擦"
        self._last_cell = cell
        if self._will_change(cell, color):
            self.doc.checkpoint(self._stroke_label)
            self._stroke_changed = True
            self._paint_stroke(cell, color)
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if not self._drawing or self.doc is None or not (event.buttons() & Qt.MouseButton.LeftButton):
            super().mouseMoveEvent(event)
            return
        cell = self._cell_at(event.position())
        if cell is None:
            self._last_cell = None
            return
        if cell == self._last_cell:
            return
        color = self.color if self.tool == "pencil" else None
        cells = _line_cells(self._last_cell, cell) if self._last_cell is not None else [cell]
        for cx, cy in cells:
            point = (cx, cy)
            if point == self._last_cell:
                continue
            if not self._will_change(point, color):
                continue
            if not self._stroke_changed:
                self.doc.checkpoint(self._stroke_label)
                self._stroke_changed = True
            self._paint_stroke(point, color)
        self._last_cell = cell
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._drawing:
            was_changed = self._stroke_changed
            self._drawing = False
            self._stroke_changed = False
            self._last_cell = None
            if was_changed:
                self.documentEdited.emit()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        modifiers = event.modifiers()
        ctrl = bool(modifiers & Qt.KeyboardModifier.ControlModifier)
        shift = bool(modifiers & Qt.KeyboardModifier.ShiftModifier)
        if ctrl and event.key() == Qt.Key.Key_Z:
            if shift:
                self.redoRequested.emit()
            else:
                self.undoRequested.emit()
            return
        if ctrl and event.key() == Qt.Key.Key_Y:
            self.redoRequested.emit()
            return
        super().keyPressEvent(event)


class SpeciesCard(QFrame):
    clicked = Signal(str)

    def __init__(self, species: Species, frame: PixelFrame, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.species_id = species.id
        self.setObjectName("speciesCard")
        self.setProperty("selected", "false")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setToolTip(f"{species.name} · {species.tagline}\n性格：{'、'.join(species.traits)}")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 7, 8, 7)
        layout.setSpacing(8)
        self.preview = SpriteView(frame, target_pixels=32, padding=2, radius=9, dark="#111D2F", light="#16263A")
        layout.addWidget(self.preview)
        texts = QVBoxLayout()
        texts.setContentsMargins(0, 0, 0, 0)
        texts.setSpacing(0)
        self.name_label = QLabel(species.name)
        self.name_label.setStyleSheet("font-size: 14px; font-weight: 800; color: #F3ECDD; background: transparent;")
        self.name_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.tagline_label = QLabel(species.tagline)
        self.tagline_label.setStyleSheet("font-size: 10px; font-weight: 500; color: #8FA2BA; background: transparent;")
        self.tagline_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        texts.addWidget(self.name_label)
        texts.addWidget(self.tagline_label)
        layout.addLayout(texts, 1)
        self.setFixedHeight(55)

    def set_frame(self, frame: PixelFrame) -> None:
        self.preview.set_frame(frame)

    def set_selected(self, selected: bool) -> None:
        self.setProperty("selected", "true" if selected else "false")
        repolish(self)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit(self.species_id)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit(self.species_id)
            return
        super().keyPressEvent(event)


class CandidateCard(QFrame):
    clicked = Signal(object)
    doubleClicked = Signal(object)

    def __init__(self, character: GeneratedCharacter, index: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.character = character
        self.index = index
        self.setObjectName("candidateCard")
        self.setProperty("selected", "false")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(f"候选角色 {character.name}，{character.species_name}")
        self.setToolTip("点击选择这个角色，再点“带进工作室”。双击可以直接进入。")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 10, 13, 11)
        layout.setSpacing(4)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(2, 0, 2, 0)
        index_label = make_label(f"{index + 1:02d} 号候选", "tiny")
        index_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        accessory_label = QLabel(ACCESSORY_LABELS.get(character.accessory, "小配饰"))
        accessory_label.setStyleSheet(
            "font-size: 10px; font-weight: 700; color: #A9BED6; background-color: rgba(255,255,255,0.055);"
            "border: 1px solid rgba(255,255,255,0.055); border-radius: 8px; padding: 2px 7px;"
        )
        accessory_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        top_row.addWidget(index_label)
        top_row.addStretch(1)
        top_row.addWidget(accessory_label)
        layout.addLayout(top_row)

        self.preview = SpriteView(character.frame, target_pixels=128, padding=5, radius=12, dark="#111C2D", light="#182A40")
        layout.addWidget(self.preview, 0, Qt.AlignmentFlag.AlignHCenter)

        self.name_label = QLabel(character.name)
        self.name_label.setStyleSheet("font-size: 20px; font-weight: 800; color: #F3ECDD; background: transparent;")
        self.name_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.name_label)

        bottom_row = QHBoxLayout()
        bottom_row.setContentsMargins(0, 0, 0, 0)
        sub = QLabel(f"{character.species_name}  ·  {character.palette_name}")
        sub.setStyleSheet("font-size: 11px; color: #8FA2BA; background: transparent;")
        sub.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.select_hint = QLabel("点击选择")
        self.select_hint.setStyleSheet("font-size: 11px; font-weight: 600; color: #798DA7; background: transparent;")
        self.select_hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        bottom_row.addWidget(sub)
        bottom_row.addStretch(1)
        bottom_row.addWidget(self.select_hint)
        layout.addLayout(bottom_row)

    def set_selected(self, selected: bool) -> None:
        self.setProperty("selected", "true" if selected else "false")
        self.select_hint.setText("已选中  ✓" if selected else "点击选择")
        self.select_hint.setStyleSheet(
            f"font-size: 11px; font-weight: 700; color: {ACCENT if selected else '#798DA7'}; background: transparent;"
        )
        repolish(self)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit(self)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.doubleClicked.emit(self)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit(self)
            return
        super().keyPressEvent(event)


class FrameThumb(QFrame):
    clicked = Signal(int)

    def __init__(self, index: int, frame: PixelFrame, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.index = index
        self.setObjectName("frameThumb")
        self.setProperty("selected", "false")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedSize(79, 93)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 3)
        layout.setSpacing(0)
        preview = SpriteView(frame, target_pixels=64, padding=2, radius=8, dark="#111C2D", light="#182A40")
        layout.addWidget(preview, 0, Qt.AlignmentFlag.AlignHCenter)
        self.caption = QLabel(f"{index + 1:02d}")
        self.caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.caption.setStyleSheet("font-size: 10px; font-weight: 700; color: #8298B5; background: transparent;")
        self.caption.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.caption)

    def set_selected(self, selected: bool) -> None:
        self.setProperty("selected", "true" if selected else "false")
        self.caption.setStyleSheet(
            f"font-size: 10px; font-weight: 800; color: {ACCENT if selected else '#8298B5'}; background: transparent;"
        )
        repolish(self)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit(self.index)
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit(self.index)
            return
        super().keyPressEvent(event)


class GalleryCard(QFrame):
    openRequested = Signal(str)
    deleteRequested = Signal(str)

    def __init__(self, summary: ProjectSummary, frame: PixelFrame, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.summary = summary
        self.setObjectName("galleryCard")
        palette = get_palette(summary.palette)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(7)
        self.preview = SpriteView(frame, target_pixels=192, padding=10, radius=16, dark="#101C2D", light="#182A40")
        layout.addWidget(self.preview, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(2)

        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title = QLabel(summary.name)
        title.setStyleSheet("font-size: 18px; font-weight: 800; color: #F3ECDD; background: transparent;")
        title_row.addWidget(title, 1)
        colors = QHBoxLayout()
        colors.setSpacing(3)
        for color in palette.preview_colors:
            dot = QLabel()
            dot.setFixedSize(9, 9)
            dot.setStyleSheet(f"background-color: {color}; border-radius: 4px; border: none;")
            colors.addWidget(dot)
        title_row.addLayout(colors)
        layout.addLayout(title_row)

        from ..core.generator import SPECIES_BY_ID

        species = SPECIES_BY_ID.get(summary.species)
        species_name = species.name if species else summary.species
        sub = make_label(f"{species_name}  ·  {palette.name}", "small")
        layout.addWidget(sub)

        meta_row = QHBoxLayout()
        meta_row.setContentsMargins(0, 0, 0, 0)
        meta_row.setSpacing(6)
        for text in (f"{summary.frame_count} 帧", f"{summary.width}×{summary.height}"):
            pill = QLabel(text)
            pill.setStyleSheet(
                "font-size: 10px; font-weight: 600; color: #B9C8DC; background-color: rgba(255,255,255,0.055);"
                "border-radius: 8px; padding: 3px 8px; border: none;"
            )
            meta_row.addWidget(pill)
        meta_row.addStretch(1)
        time_label = make_label(summary.modified_label, "tiny")
        meta_row.addWidget(time_label)
        layout.addLayout(meta_row)
        layout.addSpacing(3)

        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(6)
        open_button = QPushButton("打开编辑")
        open_button.setProperty("role", "amberOutline")
        open_button.setCursor(Qt.CursorShape.PointingHandCursor)
        open_button.setToolTip(f"打开 {summary.name} 继续编辑")
        open_button.clicked.connect(lambda: self.openRequested.emit(self.summary.project_id))
        delete_button = QPushButton("删除")
        delete_button.setProperty("role", "danger")
        delete_button.setCursor(Qt.CursorShape.PointingHandCursor)
        delete_button.setToolTip(f"从作品库中删除 {summary.name}")
        delete_button.clicked.connect(lambda: self.deleteRequested.emit(self.summary.project_id))
        actions.addWidget(open_button)
        actions.addWidget(delete_button)
        actions.addStretch(1)
        layout.addLayout(actions)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.openRequested.emit(self.summary.project_id)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class ToastLabel(QLabel):
    """浮在主窗口顶部的轻量提示条。"""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.hide()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def popup(self, message: str, kind: str = "info") -> None:
        palette = {
            "info": ("#21344D", "#4C6B8F", "#F3ECDD"),
            "success": ("#153C34", "#2D7B68", "#A5F1DD"),
            "error": ("#4A2430", "#8A4050", "#FFD2D6"),
        }
        bg, border, color = palette.get(kind, palette["info"])
        self.setText(message)
        self.setStyleSheet(
            f"background-color: {bg}; border: 1px solid {border}; border-radius: 13px;"
            f"color: {color}; font-size: 13px; font-weight: 700; padding: 10px 20px;"
        )
        self.adjustSize()
        self.show()
        self.raise_()
        self._timer.start(2600)


__all__ = [
    "CandidateCard",
    "FrameThumb",
    "GalleryCard",
    "PixelCanvas",
    "SpeciesCard",
    "SpriteView",
    "ToastLabel",
    "_line_cells",
    "make_label",
    "qimage_from_frame",
]
