from __future__ import annotations

import json
from pathlib import Path

import pytest

from idiom_pixel_factory.core.projects import ProjectError, ProjectStore


def test_save_assigns_id_and_roundtrip(tmp_path, cat_doc):
    store = ProjectStore(tmp_path / "projects")
    assert store.list_projects() == []
    pid = store.save(cat_doc)
    assert pid and cat_doc.project_id == pid
    path = store.root / f"{pid}.pxf"
    assert path.exists()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["format"] == "idiom-pixel-factory"
    assert data["name"] == "星尘绒球"
    assert data["project_id"] == pid
    assert data["updated_at"]
    assert not list(store.root.glob("*.tmp"))
    loaded = store.load(pid)
    assert loaded.name == cat_doc.name
    assert loaded.species == cat_doc.species
    assert loaded.palette == cat_doc.palette
    assert loaded.seed == cat_doc.seed
    assert loaded.fps == cat_doc.fps
    assert loaded.project_id == pid
    assert loaded.to_dict()["frames"] == cat_doc.to_dict()["frames"]
    assert loaded.can_undo is False


def test_overwrite_and_list_summary(tmp_path, cat_doc):
    store = ProjectStore(tmp_path / "projects")
    pid = store.save(cat_doc)
    cat_doc.name = "新名字"
    cat_doc.checkpoint("加一帧")
    cat_doc.add_frame(duplicate=True, record=False)
    cat_doc.set_fps(10)
    assert store.save(cat_doc) == pid
    summaries = store.list_projects()
    assert len(summaries) == 1
    summary = summaries[0]
    assert summary.project_id == pid
    assert summary.name == "新名字"
    assert summary.frame_count == 2
    assert summary.fps == 10
    assert summary.width == 32 and summary.height == 32
    assert summary.modified_label.startswith("今天 ")
    assert store.load(pid).fps == 10
    assert len(store.load(pid).frames) == 2


def test_multiple_projects_sorted_by_updated_at(tmp_path, cat_doc):
    from idiom_pixel_factory.core.generator import generate_one

    store = ProjectStore(tmp_path / "projects")
    first = store.save(cat_doc)
    doc2 = cat_doc.__class__.from_dict(cat_doc.to_dict())
    doc2.project_id = ""
    doc2.name = "第二个"
    second = store.save(doc2)
    assert first != second
    # 更新文件里的保存时间，验证作品库按更新时间倒序排列
    path = store.root / f"{first}.pxf"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["updated_at"] = "2099-01-01T00:00:00"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    names = [summary.name for summary in store.list_projects()]
    assert names == ["星尘绒球", "第二个"]
    data["updated_at"] = "2000-01-01T00:00:00"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    assert [s.project_id for s in store.list_projects()] == [second, first]
    # 重新保存第一个项目会把它的更新时间刷新为最新，因此排到最前
    cat_doc.name = "又改了"
    store.save(cat_doc)
    refreshed = store.list_projects()
    assert [s.project_id for s in refreshed] == [first, second]
    assert refreshed[0].name == "又改了"


def test_corrupt_file_is_skipped_not_deleted(tmp_path, cat_doc):
    store = ProjectStore(tmp_path / "projects")
    store.save(cat_doc)
    broken = store.root / "broken.pxf"
    broken.write_text("{not json", encoding="utf-8")
    wrong = store.root / "wrong.pxf"
    wrong.write_text(json.dumps({"format": "other"}), encoding="utf-8")
    assert [s.project_id for s in store.list_projects()] == [cat_doc.project_id]
    assert broken.exists() and wrong.exists()
    with pytest.raises(ProjectError):
        store.load("broken")
    with pytest.raises(ProjectError):
        store.load("wrong")


def test_delete_and_invalid_ids(tmp_path, cat_doc):
    store = ProjectStore(tmp_path / "projects")
    pid = store.save(cat_doc)
    store.delete(pid)
    assert not (store.root / f"{pid}.pxf").exists()
    assert store.list_projects() == []
    store.delete(pid)  # 幂等
    for bad in ("../secret", "a/b", "a\\b", "", ".."):
        with pytest.raises(ProjectError):
            store.load(bad)


def test_load_missing_raises(tmp_path):
    store = ProjectStore(tmp_path / "nope")
    with pytest.raises(ProjectError):
        store.load("pxf-does-not-exist")


def test_save_failure_wrapped(tmp_path, cat_doc):
    blocker = tmp_path / "blocked"
    blocker.write_text("I am a file, not a directory", encoding="utf-8")
    store = ProjectStore(blocker / "projects")
    with pytest.raises(ProjectError) as info:
        store.save(cat_doc)
    assert "保存失败" in str(info.value)
