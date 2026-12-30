"""角色工坊页面：挑选物种、配色、尺寸和种子，生成六个候选小家伙。"""

from __future__ import annotations

import random

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QIntValidator, QPainter, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..core.generator import (
    CANVAS_SIZES,
    DEFAULT_SIZE,
    SPECIES,
    SPECIES_BY_ID,
    GeneratedCharacter,
    generate_candidates,
    generate_one,
)
from ..core.palettes import PALETTES, Palette, get_palette
from .components import CandidateCard, SpeciesCard, make_label

ICON_SEEDS: dict[str, int] = {
    "cat": 48218,
    "fox": 48217,
    "robot": 314159,
    "wizard": 271828,
    "mushroom": 161803,
    "dino": 141421,
}


def _palette_icon(palette: Palette) -> QIcon:
    pixmap = QPixmap(38, 16)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(Qt.PenStyle.NoPen)
    for index, color in enumerate(palette.preview_colors):
        painter.setBrush(QColor(color))
        painter.drawRoundedRect(index * 10, 3, 8, 9, 2.5, 2.5)
    painter.end()
    return QIcon(pixmap)


def _step_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setStyleSheet("font-size: 13px; font-weight: 800; color: #E9E2D4; background: transparent;")
    return label


class GeneratorPage(QWidget):
    characterChosen = Signal(object)
    notify = Signal(str, str)

    def __init__(self, *, initial_seed: int | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.species_id = "cat"
        self.palette_id = "mint"
        self.size = DEFAULT_SIZE
        self.base_seed = int(initial_seed) % 1_000_000 if initial_seed is not None else random.SystemRandom().randrange(100000, 1000000)
        self.candidates: list[GeneratedCharacter] = []
        self.selected_index = 0
        self.cards: list[CandidateCard] = []
        self.species_cards: dict[str, SpeciesCard] = {}
        self.palette_buttons: dict[str, QPushButton] = {}
        self.size_buttons: dict[int, QPushButton] = {}
        self._build_ui()
        self._refresh_candidates()

    # ---------- 界面搭建 ----------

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
        layout.setContentsMargins(34, 4, 34, 34)
        layout.setSpacing(20)

        # ---- 开场标题 ----
        hero = QHBoxLayout()
        hero.setContentsMargins(2, 0, 2, 0)
        hero.setSpacing(26)
        hero_copy = QVBoxLayout()
        hero_copy.setSpacing(7)
        eyebrow = make_label("IDEA  →  PIXEL  →  CHARACTER    /    一个只在本地运行的像素创作工具", "eyebrow")
        hero_copy.addWidget(eyebrow)
        title = QLabel(
            '<span style="font-size:38px; font-weight:900; color:#F3ECDD;">把一个小小的想法，</span><br>'
            '<span style="font-size:38px; font-weight:900; color:#F3ECDD;">养成</span>'
            '<span style="font-size:38px; font-weight:900; color:#FFC65C;">像素世界的小居民。</span>'
        )
        title.setTextFormat(Qt.TextFormat.RichText)
        title.setStyleSheet("background: transparent;")
        title.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        hero_copy.addWidget(title)
        lead = make_label(
            "选一种小家伙，挑一套喜欢的颜色，再交给一颗种子。所有角色都是在你的电脑里，一格一格画出来的。",
            "body",
        )
        lead.setWordWrap(True)
        hero_copy.addWidget(lead)
        hero.addLayout(hero_copy, 1)

        stats = QFrame()
        stats.setObjectName("cardSoft")
        stats.setFixedSize(386, 110)
        stats_layout = QHBoxLayout(stats)
        stats_layout.setContentsMargins(18, 13, 18, 13)
        stats_layout.setSpacing(0)
        for index, (number, label) in enumerate((("06", "个角色原型"), ("08", "套本地色盘"), ("∞", "颗灵感种子"))):
            block = QVBoxLayout()
            block.setSpacing(0)
            number_label = QLabel(number)
            number_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            number_label.setStyleSheet(
                "font-family: Georgia, 'Times New Roman', serif; font-size: 31px; font-weight: 700; color: #FFC65C; background: transparent;"
            )
            label_widget = QLabel(label)
            label_widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label_widget.setStyleSheet("font-size: 11px; font-weight: 600; color: #9DB1C9; background: transparent;")
            block.addWidget(number_label)
            block.addWidget(label_widget)
            stats_layout.addLayout(block, 1)
            if index < 2:
                divider = QFrame()
                divider.setFixedWidth(1)
                divider.setStyleSheet("background-color: #2A3E57; border: none;")
                stats_layout.addWidget(divider)
        hero.addWidget(stats, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(hero)

        # ---- 设置面板 + 候选结果 ----
        body = QHBoxLayout()
        body.setSpacing(24)
        layout.addLayout(body, 1)

        settings = QFrame()
        settings.setObjectName("card")
        settings.setFixedWidth(388)
        settings_layout = QVBoxLayout(settings)
        settings_layout.setContentsMargins(20, 18, 20, 18)
        settings_layout.setSpacing(10)

        head_row = QHBoxLayout()
        head_row.setSpacing(8)
        head_row.addWidget(make_label("角色设置", "sectionTitle"))
        head_row.addStretch(1)
        head_row.addWidget(make_label("全部本地生成", "badge"))
        settings_layout.addLayout(head_row)

        # ① 物种
        settings_layout.addWidget(_step_label("① 它是谁？"))
        species_grid = QGridLayout()
        species_grid.setHorizontalSpacing(8)
        species_grid.setVerticalSpacing(7)
        for index, species in enumerate(SPECIES):
            icon_frame = generate_one(species.id, self.palette_id, ICON_SEEDS[species.id], 32).frame
            card = SpeciesCard(species, icon_frame)
            card.clicked.connect(self._select_species)
            self.species_cards[species.id] = card
            species_grid.addWidget(card, index // 2, index % 2)
        settings_layout.addLayout(species_grid)

        # ② 配色
        settings_layout.addSpacing(1)
        palette_head = QHBoxLayout()
        palette_head.addWidget(_step_label("② 给它什么颜色？"))
        palette_head.addStretch(1)
        palette_head.addWidget(make_label("点一下，换整套色盘", "tiny"))
        settings_layout.addLayout(palette_head)
        palette_grid = QGridLayout()
        palette_grid.setHorizontalSpacing(7)
        palette_grid.setVerticalSpacing(6)
        self.palette_group = QButtonGroup(self)
        self.palette_group.setExclusive(True)
        for index, palette in enumerate(PALETTES):
            button = QPushButton(palette.name)
            button.setProperty("role", "palette")
            button.setCheckable(True)
            button.setChecked(palette.id == self.palette_id)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setIcon(_palette_icon(palette))
            button.setIconSize(QSize(38, 16))
            button.setToolTip(f"{palette.name}：{palette.mood}")
            button.clicked.connect(lambda checked=False, palette_id=palette.id: self._select_palette(palette_id))
            self.palette_group.addButton(button)
            self.palette_buttons[palette.id] = button
            palette_grid.addWidget(button, index // 2, index % 2)
        settings_layout.addLayout(palette_grid)

        # ③ 尺寸
        settings_layout.addSpacing(1)
        settings_layout.addWidget(_step_label("③ 要多大颗粒的像素？"))
        size_row = QHBoxLayout()
        size_row.setSpacing(6)
        self.size_group = QButtonGroup(self)
        self.size_group.setExclusive(True)
        for size, _label in CANVAS_SIZES:
            button = QPushButton({16: "16 · 迷你", 32: "32 · 经典", 64: "64 · 双倍"}[size])
            button.setProperty("role", "chip")
            button.setCheckable(True)
            button.setChecked(size == self.size)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip({16: "粗颗粒、复古迷你尺寸", 32: "最经典的小像素尺寸", 64: "双倍像素，适合更细致的手工修改"}[size])
            button.clicked.connect(lambda checked=False, chosen=size: self._select_size(chosen))
            self.size_group.addButton(button)
            self.size_buttons[size] = button
            size_row.addWidget(button, 1)
        settings_layout.addLayout(size_row)

        # ④ 种子
        settings_layout.addSpacing(1)
        seed_head = QHBoxLayout()
        seed_head.addWidget(_step_label("④ 今天用哪颗种子？"))
        seed_head.addStretch(1)
        seed_head.addWidget(make_label("同样的种子，会遇到同一批小家伙", "tiny"))
        settings_layout.addLayout(seed_head)
        seed_row = QHBoxLayout()
        seed_row.setSpacing(7)
        self.seed_edit = QLineEdit(f"{self.base_seed:06d}")
        self.seed_edit.setValidator(QIntValidator(0, 999999, self))
        self.seed_edit.setMaxLength(6)
        self.seed_edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.seed_edit.setFixedWidth(112)
        self.seed_edit.setToolTip("输入 0–999999 的种子数字，按回车即可生成")
        self.seed_edit.returnPressed.connect(self._apply_seed_from_edit)
        self.seed_edit.editingFinished.connect(self._apply_seed_from_edit)
        seed_row.addWidget(self.seed_edit)
        random_seed_button = QPushButton("换一颗")
        random_seed_button.setProperty("role", "outline")
        random_seed_button.setCursor(Qt.CursorShape.PointingHandCursor)
        random_seed_button.setToolTip("随机换一颗种子，再重新生成候选角色")
        random_seed_button.clicked.connect(self._roll_new_seed)
        random_seed_button.setStyleSheet("padding: 7px 13px;")
        seed_row.addWidget(random_seed_button)
        seed_row.addStretch(1)
        settings_layout.addLayout(seed_row)

        self.generate_button = QPushButton("换一颗新种子 · 生成 6 个候选")
        self.generate_button.setProperty("role", "amberOutline")
        self.generate_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.generate_button.setMinimumHeight(44)
        self.generate_button.setToolTip("随机挑一颗新种子，重新生成六个候选角色")
        self.generate_button.clicked.connect(self._roll_new_seed)
        settings_layout.addWidget(self.generate_button)
        settings_layout.addWidget(make_label("每个角色都由本地规则重新绘制，不加载外部素材。", "tiny"))

        body.addWidget(settings, 0, Qt.AlignmentFlag.AlignTop)

        # ---- 右侧：候选角色 ----
        results = QVBoxLayout()
        results.setSpacing(11)
        results_head = QHBoxLayout()
        results_head.setSpacing(10)
        results_head.addWidget(make_label("候选居民", "sectionTitle"))
        results_head.addSpacing(4)
        self.results_meta = make_label("", "small")
        results_head.addWidget(self.results_meta)
        results_head.addStretch(1)
        self.results_count = make_label("6 位候选", "badge")
        results_head.addWidget(self.results_count)
        results.addLayout(results_head)

        self.cards_grid = QGridLayout()
        self.cards_grid.setHorizontalSpacing(14)
        self.cards_grid.setVerticalSpacing(14)
        self.cards_grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        for column in range(3):
            self.cards_grid.setColumnStretch(column, 1)
        results.addLayout(self.cards_grid)
        results.addStretch(1)

        take_row = QHBoxLayout()
        take_row.setSpacing(12)
        take_row.setContentsMargins(0, 2, 0, 0)
        self.selection_label = make_label("还没有选中角色", "body")
        self.selection_label.setWordWrap(True)
        take_row.addWidget(self.selection_label, 1)
        self.take_button = QPushButton("带进工作室  →")
        self.take_button.setProperty("role", "primary")
        self.take_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.take_button.setMinimumWidth(188)
        self.take_button.setToolTip("把这个角色带进像素工作室，开始涂改、做动画和导出")
        self.take_button.clicked.connect(self._take_selected)
        take_row.addWidget(self.take_button)
        results.addLayout(take_row)
        body.addLayout(results, 1)

    # ---------- 选项事件 ----------

    def _select_species(self, species_id: str) -> None:
        if species_id not in SPECIES_BY_ID or species_id == self.species_id:
            return
        self.species_id = species_id
        self._sync_species_cards()
        self._refresh_candidates()

    def _select_palette(self, palette_id: str) -> None:
        if palette_id not in {palette.id for palette in PALETTES} or palette_id == self.palette_id:
            return
        self.palette_id = palette_id
        for pid, button in self.palette_buttons.items():
            button.setChecked(pid == palette_id)
        self._sync_species_cards()
        self._refresh_candidates()

    def _select_size(self, size: int) -> None:
        if size == self.size:
            return
        self.size = size
        for pixels, button in self.size_buttons.items():
            button.setChecked(pixels == size)
        self._refresh_candidates()

    def _sync_species_cards(self) -> None:
        for species in SPECIES:
            card = self.species_cards[species.id]
            card.set_selected(species.id == self.species_id)
            card.set_frame(generate_one(species.id, self.palette_id, ICON_SEEDS[species.id], 32).frame)

    def _apply_seed_from_edit(self) -> None:
        text = self.seed_edit.text().strip()
        if not text.isdigit():
            self.seed_edit.setText(f"{self.base_seed:06d}")
            return
        seed = int(text) % 1_000_000
        if seed == self.base_seed:
            self.seed_edit.setText(f"{seed:06d}")
            return
        self.base_seed = seed
        self.seed_edit.setText(f"{seed:06d}")
        self._refresh_candidates()

    def _roll_new_seed(self) -> None:
        new_seed = self.base_seed
        for _ in range(10):
            new_seed = random.SystemRandom().randrange(100000, 1000000)
            if new_seed != self.base_seed:
                break
        self.base_seed = new_seed
        self.seed_edit.setText(f"{new_seed:06d}")
        self._refresh_candidates()

    # ---------- 候选渲染与选择 ----------

    def _clear_cards(self) -> None:
        while self.cards_grid.count():
            item = self.cards_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self.cards = []

    def _refresh_candidates(self) -> None:
        species = SPECIES_BY_ID[self.species_id]
        palette = get_palette(self.palette_id)
        self.candidates = generate_candidates(
            self.species_id,
            self.palette_id,
            self.base_seed,
            size=self.size,
            count=6,
        )
        self._sync_species_cards()
        self._clear_cards()
        for index, character in enumerate(self.candidates):
            card = CandidateCard(character, index)
            card.clicked.connect(self._on_card_clicked)
            card.doubleClicked.connect(self._on_card_double_clicked)
            self.cards.append(card)
            self.cards_grid.addWidget(card, index // 3, index % 3)
        self.selected_index = min(self.selected_index, len(self.candidates) - 1)
        if self.selected_index < 0:
            self.selected_index = 0
        self._sync_selection()
        self.results_meta.setText(f"{species.name}  ·  {palette.name}  ·  {self.size}×{self.size}  ·  种子 {self.base_seed:06d}")
        self.results_count.setText(f"{len(self.candidates)} 位候选")

    def _sync_selection(self) -> None:
        for index, card in enumerate(self.cards):
            card.set_selected(index == self.selected_index)
        if 0 <= self.selected_index < len(self.candidates):
            char = self.candidates[self.selected_index]
            self.selection_label.setText(f"已选中：{char.name}  ·  {char.species_name}  ·  {char.palette_name}")
            self.take_button.setEnabled(True)
        else:
            self.selection_label.setText("还没有选中角色")
            self.take_button.setEnabled(False)

    def _on_card_clicked(self, card: CandidateCard) -> None:
        self.selected_index = card.index
        self._sync_selection()

    def _on_card_double_clicked(self, card: CandidateCard) -> None:
        self.selected_index = card.index
        self._sync_selection()
        self._take_selected()

    def _take_selected(self) -> None:
        if 0 <= self.selected_index < len(self.candidates):
            self.characterChosen.emit(self.candidates[self.selected_index])

    def start_new_character(self) -> None:
        """从作品库点“创作新角色”回来时，给一颗新种子让画面有点新鲜感。"""
        self._roll_new_seed()


__all__ = ["GeneratorPage", "ICON_SEEDS"]
