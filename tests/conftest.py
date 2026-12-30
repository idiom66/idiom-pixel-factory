"""pytest 公共夹具：把 Qt 指向无界面平台，避免测试时弹出窗口。"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_LOGGING_RULES", "qt.qpa.*=false")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from idiom_pixel_factory.core.generator import character_to_document, generate_one  # noqa: E402


@pytest.fixture(scope="session")
def qapp():
    from idiom_pixel_factory.app import create_application

    app = create_application([])
    yield app


@pytest.fixture
def cat_doc():
    return character_to_document(generate_one("cat", "mint", 48213, 32))


@pytest.fixture
def tmp_store(tmp_path):
    from idiom_pixel_factory.core.projects import ProjectStore

    return ProjectStore(tmp_path / "projects")
