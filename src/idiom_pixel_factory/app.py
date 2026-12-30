"""应用入口：创建 QApplication、应用主题并打开主窗口。"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from . import APP_NAME, __version__
from .ui.main_window import MainWindow
from .ui.theme import STYLESHEET, UI_FONT


def create_application(argv: list[str] | None = None) -> QApplication:
    app = QApplication.instance()
    is_new = app is None
    if app is None:
        app = QApplication(list(sys.argv if argv is None else argv))
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName("idiom")
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")
    app.setFont(QFont(UI_FONT, 10))
    app.setStyleSheet(STYLESHEET)
    icon_path = Path(__file__).resolve().parent / "assets" / "app_icon.png"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    if is_new:
        app.setProperty("_idiom_created_by_entry", True)
    return app


def main() -> int:
    try:
        app = create_application(sys.argv)
        window = MainWindow()
        window.show()
        return app.exec()
    except Exception as error:  # pragma: no cover - 启动级兜底，尽量给用户一个可读提示
        app = QApplication.instance()
        if app is None:
            raise
        QMessageBox.critical(None, APP_NAME, f"启动时遇到问题：\n{error}")
        return 1


__all__ = ["create_application", "main"]
