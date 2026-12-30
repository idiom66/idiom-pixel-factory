"""作品库页面：浏览、打开和删除本机保存的像素角色项目。"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..core.generator import generate_one
from ..core.projects import ProjectError, ProjectStore, ProjectSummary
from .components import GalleryCard, SpriteView, make_label


class GalleryPage(QWidget):
    openProject = Signal(str)
    newCharacter = Signal()
    notify = Signal(str, str)

    def __init__(self, store: ProjectStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.store = store
        self.summaries: list[ProjectSummary] = []
        self.cards: list[GalleryCard] = []
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)
        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(34, 4, 34, 38)
        layout.setSpacing(16)

        hero = QHBoxLayout()
        hero.setSpacing(24)
        copy = QVBoxLayout()
        copy.setSpacing(6)
        copy.addWidget(make_label("LOCAL COLLECTION  /  只属于这台电脑的作品集", "eyebrow"))
        title = make_label("我的作品库", "heroTitle")
        copy.addWidget(title)
        lead = make_label(
            "你的小家伙们都住在这里。每一个都可以继续涂改、加上动画，变成只属于你的作品。",
            "body",
        )
        lead.setWordWrap(True)
        copy.addWidget(lead)
        hero.addLayout(copy, 1)
        new_button = QPushButton("+ 创作新角色")
        new_button.setProperty("role", "primary")
        new_button.setCursor(Qt.CursorShape.PointingHandCursor)
        new_button.setToolTip("回到角色工坊，换一颗新种子创作新的小家伙")
        new_button.clicked.connect(lambda checked=False: self.newCharacter.emit())
        hero.addWidget(new_button, 0, Qt.AlignmentFlag.AlignBottom)
        layout.addLayout(hero)

        info = QHBoxLayout()
        info.setSpacing(10)
        self.count_badge = make_label("共 0 件作品", "badgeAmber")
        info.addWidget(self.count_badge)
        info.addStretch(1)
        self.path_label = make_label("", "tiny")
        self.path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        info.addWidget(self.path_label)
        layout.addLayout(info)

        self.grid = QGridLayout()
        self.grid.setContentsMargins(0, 2, 0, 0)
        self.grid.setHorizontalSpacing(16)
        self.grid.setVerticalSpacing(16)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        for column in range(4):
            self.grid.setColumnStretch(column, 1)
        layout.addLayout(self.grid)
        layout.addStretch(1)

        # 空状态：展示一位用本地生成器画出来的示例居民，邀请用户去创作。
        self.empty_widget = QFrame()
        self.empty_widget.setObjectName("cardSoft")
        self.empty_widget.setMinimumHeight(430)
        empty_layout = QVBoxLayout(self.empty_widget)
        empty_layout.setContentsMargins(24, 28, 24, 30)
        empty_layout.setSpacing(10)
        sample = generate_one("cat", "mint", 48213, 32).frame
        preview = SpriteView(sample, target_pixels=192, padding=10, radius=18)
        empty_layout.addWidget(preview, 0, Qt.AlignmentFlag.AlignHCenter)
        empty_title = QLabel("作品库还是空的")
        empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_title.setStyleSheet("font-size: 22px; font-weight: 800; color: #F3ECDD; background: transparent;")
        empty_layout.addWidget(empty_title)
        empty_text = QLabel("去工坊造一个小家伙吧。把它带进工作室、保存到本地之后，就会住进这间小屋。")
        empty_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_text.setWordWrap(True)
        empty_text.setStyleSheet("font-size: 13px; color: #AABAD0; background: transparent;")
        empty_layout.addWidget(empty_text)
        empty_button = QPushButton("去角色工坊，认识第一位居民  →")
        empty_button.setProperty("role", "primary")
        empty_button.setCursor(Qt.CursorShape.PointingHandCursor)
        empty_button.clicked.connect(lambda checked=False: self.newCharacter.emit())
        empty_layout.addSpacing(4)
        empty_layout.addWidget(empty_button, 0, Qt.AlignmentFlag.AlignHCenter)
        self.empty_widget.hide()

    def refresh(self) -> None:
        # 清掉旧卡片，但保留空状态部件，避免重复创建。
        self.grid.removeWidget(self.empty_widget)
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None and widget is not self.empty_widget:
                widget.setParent(None)
                widget.deleteLater()
        self.cards = []
        try:
            summaries = self.store.list_projects()
        except OSError:
            summaries = []
        self.summaries = summaries
        self.count_badge.setText(f"共 {len(summaries)} 件作品")
        self.path_label.setText(f"本地保存位置：{self.store.root}")
        self.path_label.setToolTip(str(self.store.root))
        if not summaries:
            self.grid.addWidget(self.empty_widget, 0, 0, 1, 4)
            self.empty_widget.show()
            return
        self.empty_widget.hide()
        for index, summary in enumerate(summaries):
            try:
                doc = self.store.load(summary.project_id)
                frame = doc.frames[0]
            except ProjectError:
                continue
            card = GalleryCard(summary, frame)
            card.openRequested.connect(self.openProject.emit)
            card.deleteRequested.connect(self._confirm_delete)
            self.cards.append(card)
            self.grid.addWidget(card, index // 4, index % 4)

    def _confirm_delete(self, project_id: str) -> None:
        summary = next((item for item in self.summaries if item.project_id == project_id), None)
        if summary is None:
            return
        answer = QMessageBox.question(
            self,
            "删除作品",
            f"要从作品库删除「{summary.name}」吗？\n\n删除后无法恢复；已经导出的图片和 GIF 不会受影响。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.store.delete(project_id)
        except ProjectError as exc:
            self.notify.emit(str(exc), "error")
            return
        self.refresh()
        self.notify.emit(f"已删除作品「{summary.name}」。", "info")

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.refresh()


__all__ = ["GalleryPage"]
