"""用原生 Windows Qt 渲染真实主窗口（WA_DontShowOnScreen，不弹到桌面），生成 README 用的截图和示例角色卡。

运行：.venv\\Scripts\\python.exe scripts/capture_screenshots.py
不会读写用户的真实作品库，只使用临时演示数据。
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
if sys.platform == "win32":
    # 原生 Windows Qt 平台能用 GDI 加载微软雅黑；用 WA_DontShowOnScreen 保证不弹到用户桌面。
    os.environ.setdefault("QT_QPA_PLATFORM", "windows")
else:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "1")
os.environ.setdefault("QT_LOGGING_RULES", "qt.qpa.*=false")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from idiom_pixel_factory.app import create_application  # noqa: E402
from idiom_pixel_factory.core.animations import build_animation_frames  # noqa: E402
from idiom_pixel_factory.core.exporters import export_character_card  # noqa: E402
from idiom_pixel_factory.core.generator import character_to_document, generate_one  # noqa: E402
from idiom_pixel_factory.core.projects import ProjectStore  # noqa: E402
from idiom_pixel_factory.ui.main_window import MainWindow  # noqa: E402


def pump(ms: int = 150) -> None:
    QTest.qWait(ms)
    QApplication.processEvents()


def save_picture(window: MainWindow, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    QApplication.processEvents()
    if getattr(window, "_toast", None) is not None:
        window._toast.hide()
    grabbed = window.grab()
    if not grabbed.save(str(path), "PNG"):
        raise RuntimeError(f"截图保存失败：{path}")
    print(f"saved {path} ({path.stat().st_size} bytes, {grabbed.width()}x{grabbed.height()})")


def demo_document(species: str, palette: str, seed: int, preset: str | None = None, fps: int = 8):
    character = generate_one(species, palette, seed, 32)
    doc = character_to_document(character)
    if preset:
        doc.frames = build_animation_frames(doc.frames[0], preset)
        doc.current_frame = 0
        doc.fps = fps
    return doc


def main() -> int:
    out = ROOT / "docs" / "screenshots"
    out.mkdir(parents=True, exist_ok=True)
    app = create_application([])
    with tempfile.TemporaryDirectory(prefix="idiom-pixel-factory-shots-") as temp:
        store = ProjectStore(Path(temp) / "projects")
        # 三个已经做好的示例居民，只存放在临时演示作品库里，不写入用户真实作品库。
        for species, palette, seed, preset, fps in (
            ("fox", "tangerine", 48217, "sway", 8),
            ("mushroom", "forest", 161803, "sway", 8),
            ("robot", "blueberry", 314159, None, 6),
        ):
            store.save(demo_document(species, palette, seed, preset, fps))
        pump(50)

        window = MainWindow(store=store, initial_seed=48213)
        window.resize(1480, 960)
        window.move(0, 0)
        window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        window.show()
        pump(260)

        # 1. 角色工坊（初始首页）
        save_picture(window, out / "01-workshop.png")

        # 顺便保存一张暖色狐狸工坊的备选封面，便于挑选
        window.generator._select_palette("tangerine")
        window.generator._select_species("fox")
        pump(180)
        save_picture(window, out / "01-workshop-warm.png")

        # 2. 像素工作室：选回一只薄荷小猫，带一段做好的小动画
        window.generator._select_species("cat")
        window.generator._select_palette("mint")
        pump(160)
        window.generator.cards[0].clicked.emit(window.generator.cards[0])
        window.generator.take_button.click()
        pump(220)
        studio = window.studio
        # 猫的头顶留白有限：选择能产生更多独立帧的动作模板
        for preset in ("bounce", "sway", "breathe"):
            studio.apply_preset(preset, confirm=False)
            pump(60)
            if len(studio.doc.frames) >= 3:
                break
        studio.select_frame(min(1, len(studio.doc.frames) - 1))
        studio.onion_check.setChecked(True)
        pump(180)
        save_picture(window, out / "02-studio.png")
        export_character_card(studio.doc, out / "character-card-demo.png")
        studio.onion_check.setChecked(False)
        studio.select_frame(0)
        # 把带动作的作品写回演示库
        window._autosave()
        pump(80)

        # 3. 我的作品库：当前小猫 + 三个示例居民
        window.nav_buttons[2].click()
        pump(240)
        window.gallery.path_label.setText("本地保存位置：我的文档 / idiom的像素工厂 / projects")
        save_picture(window, out / "03-gallery.png")

        # 4. 空作品库欢迎状态（另一个干净的临时库）
        empty_store = ProjectStore(Path(temp) / "empty-projects")
        window.gallery.store = empty_store
        window.gallery.refresh()
        window.gallery.path_label.setText("本地保存位置：我的文档 / idiom的像素工厂 / projects")
        pump(220)
        save_picture(window, out / "04-gallery-empty.png")

        window._autosave_timer.stop()
        studio.stop_playback()
        window._dirty = False
        window.close()
        pump(50)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
