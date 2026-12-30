"""主窗口：顶部品牌与导航、页面切换、自动保存、提示条和窗口生命周期。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QCloseEvent, QIcon, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, APP_SLOGAN, __version__
from ..core.generator import character_to_document
from ..core.projects import ProjectError, ProjectStore
from .components import ToastLabel, make_label
from .gallery_page import GalleryPage
from .generator_page import GeneratorPage
from .studio_page import StudioPage
from .theme import ACCENT, MINT


class BrandMark(QWidget):
    """用 QPainter 画的小像素星标，不依赖外部图片文件。"""

    def __init__(self, size: int = 44, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        box = self.rect()
        painter.setPen(QPen(QColor("#3B5575"), 1))
        painter.setBrush(QColor("#172B43"))
        painter.drawRoundedRect(box.adjusted(0, 0, -1, -1), 14, 14)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        pattern = (
            "........",
            "....#...",
            "...###..",
            "..#####.",
            ".#######",
            "..#####.",
            "...###..",
            "....#...",
        )
        cell = max(2, (self.width() - 14) // 8)
        offset_x = (self.width() - cell * 8) // 2
        offset_y = (self.height() - cell * 8) // 2
        for row, line in enumerate(pattern):
            for col, symbol in enumerate(line):
                if symbol == "#":
                    color = QColor(ACCENT)
                    if (row, col) in ((1, 4), (2, 3)):
                        color = QColor("#FFE3A3")
                    if (row, col) == (4, 6):
                        color = QColor(MINT)
                    painter.fillRect(offset_x + col * cell, offset_y + row * cell, cell, cell, color)
        painter.end()


class MainWindow(QMainWindow):
    def __init__(self, store: ProjectStore | str | Path | None = None, *, initial_seed: int | None = None) -> None:
        super().__init__()
        self.store = store if isinstance(store, ProjectStore) else ProjectStore(store)
        self._dirty = False
        self._current_page = 0
        self._toast = None
        self.setWindowTitle(f"{APP_NAME} · 把想法养成像素小居民")
        icon_path = Path(__file__).resolve().parent.parent / "assets" / "app_icon.png"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.setMinimumSize(1240, 820)
        self.resize(1480, 960)
        self.setStyleSheet("")  # 全局样式在 app.py 中设置；这里清空避免继承问题
        self._build_ui(initial_seed=initial_seed)
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setSingleShot(True)
        self._autosave_timer.timeout.connect(self._autosave)
        self.save_shortcut = QShortcut(QKeySequence.StandardKey.Save, self)
        self.save_shortcut.activated.connect(lambda: self.save_current(silent=False))

    # ------------------------------------------------------------------
    # 外框
    # ------------------------------------------------------------------

    def _build_ui(self, *, initial_seed: int | None) -> None:
        root = QWidget()
        root.setObjectName("appRoot")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        header_wrap = QWidget()
        header_layout = QHBoxLayout(header_wrap)
        header_layout.setContentsMargins(30, 15, 30, 11)
        header_layout.setSpacing(16)

        # 品牌
        brand = QHBoxLayout()
        brand.setSpacing(11)
        brand.addWidget(BrandMark(44))
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        name = QLabel(APP_NAME)
        name.setStyleSheet("font-size: 19px; font-weight: 900; color: #F3ECDD; background: transparent;")
        sub = QLabel("IDIOM PIXEL FACTORY  ·  LOCAL STUDIO")
        sub.setStyleSheet("font-size: 8px; font-weight: 700; color: #7F95B0; background: transparent;")
        brand_text.addWidget(name)
        brand_text.addWidget(sub)
        brand.addLayout(brand_text)
        header_layout.addLayout(brand)
        header_layout.addStretch(1)

        # 导航胶囊
        nav_frame = QFrame()
        nav_frame.setObjectName("navBar")
        nav_layout = QHBoxLayout(nav_frame)
        nav_layout.setContentsMargins(4, 4, 4, 4)
        nav_layout.setSpacing(2)
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons: list[QPushButton] = []
        for index, text in enumerate(("角色工坊", "像素工作室", "作品库")):
            button = QPushButton(text)
            button.setProperty("role", "nav")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip(
                ("从零挑选你的像素角色", "涂改像素、做动画、导出作品", "浏览保存在本机的作品")[index]
            )
            button.clicked.connect(lambda checked=False, page=index: self._on_nav_clicked(page))
            self.nav_group.addButton(button)
            self.nav_buttons.append(button)
            nav_layout.addWidget(button)
        self.nav_buttons[0].setChecked(True)
        header_layout.addWidget(nav_frame)
        header_layout.addStretch(1)

        # 右侧状态：纯本地 + 版本
        status = make_label("●  纯本地  ·  离线可用", "badge")
        header_layout.addWidget(status)
        version = make_label(f"v{__version__}", "tiny")
        header_layout.addWidget(version)
        outer.addWidget(header_wrap)

        # 三个页面
        self.stack = QStackedWidget()
        self.generator = GeneratorPage(initial_seed=initial_seed)
        self.studio = StudioPage()
        self.gallery = GalleryPage(self.store)
        self.stack.addWidget(self.generator)
        self.stack.addWidget(self.studio)
        self.stack.addWidget(self.gallery)
        outer.addWidget(self.stack, 1)
        self.stack.setCurrentIndex(0)

        self._toast = ToastLabel(root)

        # 信号连接
        self.generator.characterChosen.connect(self._open_generated_character)
        self.generator.notify.connect(self.show_toast)
        self.studio.edited.connect(self._on_studio_edited)
        self.studio.saveRequested.connect(lambda: self.save_current(silent=False))
        self.studio.notify.connect(self.show_toast)
        self.gallery.openProject.connect(self._open_saved_project)
        self.gallery.newCharacter.connect(self._new_character)
        self.gallery.notify.connect(self.show_toast)

    # ------------------------------------------------------------------
    # 导航与页面切换
    # ------------------------------------------------------------------

    def _on_nav_clicked(self, index: int) -> None:
        if index == 1 and self.studio.document is None:
            self.nav_buttons[1].setChecked(False)
            self.nav_buttons[self._current_page].setChecked(True)
            self.show_toast("先从角色工坊选一位小家伙，再带进工作室吧。", "info")
            return
        if index == self._current_page:
            self.nav_buttons[index].setChecked(True)
            return
        self.navigate_to(index)

    def navigate_to(self, index: int) -> None:
        if index == 1 and self.studio.document is None:
            return
        if index == self._current_page:
            return
        # 离开工作室前自动保存，画布不丢。
        if self._current_page == 1 and self._dirty:
            self.save_current(silent=True)
        self.studio.stop_playback()
        if index == 2:
            self.gallery.refresh()
        self._current_page = index
        self.stack.setCurrentIndex(index)
        self.nav_buttons[index].setChecked(True)

    def _new_character(self) -> None:
        self.generator.start_new_character()
        self.navigate_to(0)

    def _open_generated_character(self, character) -> None:
        doc = character_to_document(character)
        saved = False
        try:
            self.store.save(doc)
            saved = True
        except ProjectError as exc:
            self.show_toast(f"可以继续编辑，但本地作品库暂时没有保存：{exc}", "error")
        self.studio.stop_playback()
        self.studio.load_document(doc)
        self._dirty = False
        self.studio.set_saved_state(False)
        self._autosave_timer.stop()
        self._current_page = 1
        self.stack.setCurrentIndex(1)
        self.nav_buttons[1].setChecked(True)
        if saved:
            self.show_toast(f"「{doc.name}」已经住进作品库，现在可以在工作室里修改啦。", "success")

    def _open_saved_project(self, project_id: str) -> None:
        if self._current_page == 1 and self._dirty:
            self.save_current(silent=True)
        self.studio.stop_playback()
        try:
            doc = self.store.load(project_id)
        except ProjectError as exc:
            self.show_toast(str(exc), "error")
            return
        self.studio.load_document(doc)
        self._dirty = False
        self.studio.set_saved_state(False)
        self._autosave_timer.stop()
        self._current_page = 1
        self.stack.setCurrentIndex(1)
        self.nav_buttons[1].setChecked(True)
        self.show_toast(f"已打开「{doc.name}」，继续给它添一点新灵感吧。", "success")

    # ------------------------------------------------------------------
    # 编辑、保存与提示
    # ------------------------------------------------------------------

    def _on_studio_edited(self) -> None:
        self._dirty = True
        self.studio.set_saved_state(True)
        self._autosave_timer.start(1500)

    def _autosave(self) -> None:
        if self._dirty and self.studio.document is not None:
            self.save_current(silent=True)

    def save_current(self, silent: bool = False) -> bool:
        doc = self.studio.document
        if doc is None:
            return False
        if not self._dirty and doc.project_id:
            if not silent:
                self.show_toast("所有修改都已经保存好啦。", "success")
            return True
        try:
            self.store.save(doc)
        except ProjectError as exc:
            self.show_toast(str(exc), "error")
            return False
        self._dirty = False
        self._autosave_timer.stop()
        self.studio.set_saved_state(False)
        if not silent:
            self.show_toast("已保存到本地作品库。", "success")
        return True

    def show_toast(self, message: str, kind: str = "info") -> None:
        if self._toast is None:
            return
        self._toast.popup(message, kind)
        central = self.centralWidget()
        self._toast.move(max(12, (central.width() - self._toast.width()) // 2), 86)
        self._toast.raise_()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self._toast is not None and self._toast.isVisible():
            central = self.centralWidget()
            self._toast.move(max(12, (central.width() - self._toast.width()) // 2), 86)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        self.studio.stop_playback()
        if self._autosave_timer.isActive():
            self._autosave_timer.stop()
        if self._dirty and self.studio.document is not None:
            saved = self.save_current(silent=True)
            if not saved:
                answer = QMessageBox.warning(
                    self,
                    "保存失败",
                    "自动保存没有成功。你仍然可以关闭窗口，但刚才的修改可能不会保留。\n\n要先留在窗口里导出作品吗？",
                    QMessageBox.StandardButton.Close | QMessageBox.StandardButton.Cancel,
                    QMessageBox.StandardButton.Cancel,
                )
                if answer != QMessageBox.StandardButton.Close:
                    event.ignore()
                    return
        event.accept()


__all__ = ["BrandMark", "MainWindow"]
