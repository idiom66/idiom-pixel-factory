"""「午夜像素工坊」配色与全局 Qt 样式表。"""

from __future__ import annotations

from PySide6.QtWidgets import QWidget


BG = "#0B1320"
BG_GRADIENT_END = "#121D2E"
PANEL = "#131F31"
PANEL_2 = "#18273C"
PANEL_3 = "#203148"
PANEL_HOVER = "#233753"
BORDER = "#2A3E58"
BORDER_BRIGHT = "#3D5877"
TEXT = "#F3ECDD"
TEXT_SOFT = "#C4CEE0"
MUTED = "#8698B1"
MUTED_DARK = "#6D829C"
ACCENT = "#FFC65C"
ACCENT_HOVER = "#FFD47F"
ACCENT_PRESSED = "#E7B24A"
ACCENT_INK = "#2B1D05"
MINT = "#7BE0C3"
MINT_INK = "#102E28"
CORAL = "#FF8B75"
LILAC = "#BCA8FF"
DANGER = "#FF858E"
SUCCESS = "#7BE0B2"

CHECKER_DARK = "#111C2C"
CHECKER_LIGHT = "#19283D"

UI_FONT = "Microsoft YaHei UI"


STYLESHEET = f"""
* {{
    font-family: "{UI_FONT}", "Microsoft YaHei", "Segoe UI", sans-serif;
    font-size: 14px;
    color: {TEXT};
}}
QMainWindow, QWidget#appRoot {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #0A121F, stop:0.55 #0D1727, stop:1 #111C2D);
}}
QStackedWidget, QScrollArea, QScrollArea > QWidget > QWidget {{
    background: transparent;
    border: none;
}}
QScrollArea > QWidget#qt_scrollarea_viewport {{
    background: transparent;
}}
QLabel {{
    background: transparent;
}}
QLabel[role="eyebrow"] {{
    color: {ACCENT};
    font-size: 11px;
    font-weight: 800;
}}
QLabel[role="heroTitle"] {{
    color: {TEXT};
    font-size: 38px;
    font-weight: 900;
}}
QLabel[role="pageTitle"] {{
    color: {TEXT};
    font-size: 29px;
    font-weight: 900;
}}
QLabel[role="sectionTitle"] {{
    color: {TEXT};
    font-size: 16px;
    font-weight: 800;
}}
QLabel[role="body"] {{
    color: {TEXT_SOFT};
    font-size: 14px;
}}
QLabel[role="small"] {{
    color: {MUTED};
    font-size: 12px;
}}
QLabel[role="tiny"] {{
    color: {MUTED_DARK};
    font-size: 11px;
}}
QLabel[role="accent"] {{
    color: {ACCENT};
    font-weight: 700;
}}
QLabel[role="mint"] {{
    color: {MINT};
    font-weight: 700;
}}
QLabel[role="badge"] {{
    color: {MINT};
    background-color: rgba(123, 224, 195, 0.10);
    border: 1px solid rgba(123, 224, 195, 0.22);
    border-radius: 11px;
    padding: 4px 11px;
    font-size: 11px;
    font-weight: 700;
}}
QLabel[role="badgeAmber"] {{
    color: {ACCENT};
    background-color: rgba(255, 198, 92, 0.10);
    border: 1px solid rgba(255, 198, 92, 0.22);
    border-radius: 11px;
    padding: 4px 11px;
    font-size: 11px;
    font-weight: 700;
}}
QLabel[role="error"] {{
    color: {DANGER};
    font-size: 12px;
}}

QFrame#card {{
    background-color: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 20px;
}}
QFrame#cardSoft {{
    background-color: {PANEL_2};
    border: 1px solid {BORDER};
    border-radius: 16px;
}}
QFrame#hairline {{
    background-color: {BORDER};
    border: none;
    max-height: 1px;
    min-height: 1px;
}}
QFrame#candidateCard {{
    background-color: #142135;
    border: 1px solid {BORDER};
    border-radius: 18px;
}}
QFrame#candidateCard:hover {{
    background-color: #182A41;
    border-color: {BORDER_BRIGHT};
}}
QFrame#candidateCard[selected="true"] {{
    background-color: #1B2D43;
    border: 2px solid {ACCENT};
}}
QFrame#speciesCard {{
    background-color: #142135;
    border: 1px solid {BORDER};
    border-radius: 14px;
}}
QFrame#speciesCard:hover {{
    background-color: #1B2D45;
    border-color: {BORDER_BRIGHT};
}}
QFrame#speciesCard[selected="true"] {{
    background-color: #263445;
    border: 2px solid {ACCENT};
}}
QFrame#frameThumb {{
    background-color: #101C2D;
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QFrame#frameThumb:hover {{
    border-color: {BORDER_BRIGHT};
    background-color: #15243A;
}}
QFrame#frameThumb[selected="true"] {{
    border: 2px solid {ACCENT};
    background-color: #1D2D41;
}}
QFrame#galleryCard {{
    background-color: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 20px;
}}
QFrame#galleryCard:hover {{
    border-color: {BORDER_BRIGHT};
    background-color: #17263B;
}}
QFrame#stage {{
    background-color: #0D1726;
    border: 1px solid #203550;
    border-radius: 18px;
}}
QFrame#timelinePanel {{
    background-color: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 18px;
}}
QFrame#statChip {{
    background-color: rgba(255, 255, 255, 0.04);
    border: 1px solid rgba(255, 255, 255, 0.05);
    border-radius: 12px;
}}
QFrame#navBar {{
    background-color: rgba(255, 255, 255, 0.035);
    border: 1px solid #22354D;
    border-radius: 16px;
}}

QPushButton {{
    color: {TEXT};
    background-color: #1B2C43;
    border: 1px solid #2F4561;
    border-radius: 10px;
    padding: 7px 13px;
    font-weight: 600;
}}
QPushButton:hover {{
    background-color: #243A55;
    border-color: #426187;
}}
QPushButton:pressed {{
    background-color: #18283E;
}}
QPushButton:focus {{
    outline: none;
    border-color: {ACCENT};
}}
QPushButton:disabled {{
    color: #5E7188;
    background-color: #131F30;
    border-color: #203149;
}}
QPushButton[role="primary"] {{
    color: {ACCENT_INK};
    background-color: {ACCENT};
    border: 1px solid #FFD989;
    border-radius: 14px;
    padding: 13px 22px;
    font-size: 15px;
    font-weight: 800;
}}
QPushButton[role="primary"]:hover {{
    background-color: {ACCENT_HOVER};
    border-color: #FFE7B0;
}}
QPushButton[role="primary"]:pressed {{
    background-color: {ACCENT_PRESSED};
}}
QPushButton[role="primary"]:disabled {{
    color: #9C8C6D;
    background-color: #4D4432;
    border-color: #594C35;
}}
QPushButton[role="mint"] {{
    color: {MINT_INK};
    background-color: {MINT};
    border: 1px solid #A6F2DD;
    border-radius: 11px;
    padding: 8px 16px;
    font-weight: 800;
}}
QPushButton[role="mint"]:hover {{
    background-color: #9AECD4;
    border-color: #C2F8E9;
}}
QPushButton[role="mint"]:pressed {{
    background-color: #62C8AC;
}}
QPushButton[role="danger"] {{
    color: {DANGER};
    background-color: transparent;
    border: 1px solid transparent;
    padding: 6px 10px;
    font-weight: 600;
}}
QPushButton[role="danger"]:hover {{
    color: #FFADB3;
    background-color: rgba(255, 133, 142, 0.10);
    border-color: rgba(255, 133, 142, 0.25);
}}
QPushButton[role="ghost"] {{
    color: {TEXT_SOFT};
    background-color: transparent;
    border: 1px solid transparent;
    padding: 6px 10px;
}}
QPushButton[role="ghost"]:hover {{
    color: {TEXT};
    background-color: #1B2C43;
    border-color: {BORDER};
}}
QPushButton[role="outline"] {{
    color: {TEXT_SOFT};
    background-color: transparent;
    border: 1px solid {BORDER};
}}
QPushButton[role="outline"]:hover {{
    color: {TEXT};
    background-color: #1B2C43;
    border-color: {BORDER_BRIGHT};
}}
QPushButton[role="amberOutline"] {{
    color: {ACCENT};
    background-color: rgba(255, 198, 92, 0.06);
    border: 1px solid rgba(255, 198, 92, 0.38);
}}
QPushButton[role="amberOutline"]:hover {{
    background-color: rgba(255, 198, 92, 0.14);
    border-color: {ACCENT};
}}
QPushButton[role="nav"] {{
    color: #9EB0C8;
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 11px;
    padding: 8px 18px;
    font-size: 13px;
    font-weight: 700;
}}
QPushButton[role="nav"]:hover {{
    color: {TEXT};
    background-color: rgba(255, 255, 255, 0.05);
    border-color: transparent;
}}
QPushButton[role="nav"]:checked {{
    color: #241805;
    background-color: {ACCENT};
    border-color: #FFD989;
}}
QPushButton[role="tool"] {{
    color: #B7C6DB;
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 12px;
    padding: 10px 8px;
    font-size: 13px;
    font-weight: 600;
    text-align: left;
}}
QPushButton[role="tool"]:hover {{
    color: {TEXT};
    background-color: #1B2D45;
    border-color: #2D4563;
}}
QPushButton[role="tool"]:checked {{
    color: {ACCENT};
    background-color: #2A3850;
    border: 1px solid rgba(255, 198, 92, 0.62);
    font-weight: 800;
}}
QPushButton[role="chip"] {{
    color: {TEXT_SOFT};
    background-color: transparent;
    border: 1px solid {BORDER};
    border-radius: 999px;
    padding: 7px 15px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton[role="chip"]:hover {{
    color: {TEXT};
    background-color: #1D3049;
    border-color: {BORDER_BRIGHT};
}}
QPushButton[role="chip"]:checked {{
    color: #2A1D05;
    background-color: {ACCENT};
    border: 1px solid #FFD989;
    font-weight: 800;
}}
QPushButton[role="palette"] {{
    color: {TEXT_SOFT};
    background-color: #16243A;
    border: 1px solid {BORDER};
    border-radius: 11px;
    padding: 7px 10px;
    font-size: 12px;
    font-weight: 600;
    text-align: left;
}}
QPushButton[role="palette"]:hover {{
    color: {TEXT};
    background-color: #1E304A;
    border-color: {BORDER_BRIGHT};
}}
QPushButton[role="palette"]:checked {{
    color: {TEXT};
    background-color: #263850;
    border: 1px solid {ACCENT};
    font-weight: 800;
}}
QPushButton[role="swatch"] {{
    border-radius: 8px;
    border: 1px solid rgba(255, 255, 255, 0.18);
    padding: 0;
}}
QPushButton[role="swatch"]:hover {{
    border: 2px solid {TEXT};
}}
QPushButton[role="swatch"][selected="true"] {{
    border: 2px solid {TEXT};
}}
QPushButton[role="smallAction"] {{
    font-size: 12px;
    padding: 6px 10px;
    border-radius: 9px;
}}
QLineEdit {{
    color: {TEXT};
    background-color: #0E1A2A;
    border: 1px solid #2D425E;
    border-radius: 10px;
    padding: 8px 11px;
    selection-background-color: {ACCENT};
    selection-color: #261B08;
}}
QLineEdit:hover {{
    border-color: #3E5978;
}}
QLineEdit:focus {{
    border: 1px solid {ACCENT};
    background-color: #101D2E;
}}
QLineEdit#projectNameEdit {{
    color: {TEXT};
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 9px;
    padding: 4px 8px;
    font-size: 23px;
    font-weight: 900;
}}
QLineEdit#projectNameEdit:hover {{
    background-color: rgba(255, 255, 255, 0.04);
    border-color: {BORDER};
}}
QLineEdit#projectNameEdit:focus {{
    background-color: #0F1C2D;
    border: 1px solid {ACCENT};
}}
QSpinBox {{
    color: {TEXT};
    background-color: #0E1A2A;
    border: 1px solid #2D425E;
    border-radius: 9px;
    padding: 5px 6px;
    font-weight: 700;
    selection-background-color: {ACCENT};
}}
QSpinBox:focus {{
    border-color: {ACCENT};
}}
QCheckBox {{
    color: {TEXT_SOFT};
    spacing: 7px;
    font-size: 12px;
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 5px;
    border: 1px solid #3C5574;
    background-color: #0E1A2A;
}}
QCheckBox::indicator:hover {{
    border-color: {ACCENT};
}}
QCheckBox::indicator:checked {{
    background-color: {ACCENT};
    border: 2px solid #FFE3A3;
}}
QToolTip {{
    color: {TEXT};
    background-color: #203148;
    border: 1px solid #3B5675;
    padding: 6px 9px;
    border-radius: 6px;
    font-size: 12px;
}}
QMenu {{
    color: {TEXT};
    background-color: #18283D;
    border: 1px solid #334D6C;
    border-radius: 10px;
    padding: 7px;
}}
QMenu::item {{
    color: {TEXT};
    background-color: transparent;
    border-radius: 7px;
    padding: 9px 22px 9px 14px;
}}
QMenu::item:selected {{
    background-color: #2A425F;
    color: #FFFFFF;
}}
QMenu::separator {{
    height: 1px;
    background-color: #304761;
    margin: 5px 8px;
}}
QMenu::indicator {{
    width: 15px;
    height: 15px;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 9px;
    margin: 3px 1px;
}}
QScrollBar::handle:vertical {{
    background-color: #344D6C;
    min-height: 30px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical:hover {{
    background-color: #4A6D94;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 9px;
    margin: 1px 3px;
}}
QScrollBar::handle:horizontal {{
    background-color: #344D6C;
    min-width: 30px;
    border-radius: 4px;
}}
QScrollBar::handle:horizontal:hover {{
    background-color: #4A6D94;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: transparent;
}}
QDialog, QMessageBox {{
    background-color: {PANEL};
}}
QMessageBox QLabel {{
    color: {TEXT};
}}
"""


def repolish(widget: QWidget) -> None:
    """动态属性变化后让 Qt 重新应用样式。"""
    style = widget.style()
    if style is not None:
        style.unpolish(widget)
        style.polish(widget)
    widget.update()


__all__ = [
    "ACCENT",
    "ACCENT_HOVER",
    "ACCENT_INK",
    "BG",
    "BORDER",
    "BORDER_BRIGHT",
    "CHECKER_DARK",
    "CHECKER_LIGHT",
    "CORAL",
    "DANGER",
    "LILAC",
    "MINT",
    "MINT_INK",
    "MUTED",
    "MUTED_DARK",
    "PANEL",
    "PANEL_2",
    "PANEL_3",
    "PANEL_HOVER",
    "STYLESHEET",
    "SUCCESS",
    "TEXT",
    "TEXT_SOFT",
    "UI_FONT",
    "repolish",
]
