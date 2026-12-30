"""本地作品库：把每个角色项目保存成 .pxf（UTF-8 JSON）文件，不上传任何地方。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
import os
from pathlib import Path
import uuid

from .models import PixelDocument
from .palettes import get_palette

PROJECT_SUFFIX = ".pxf"


class ProjectError(Exception):
    """给用户看的项目读写错误。"""


@dataclass
class ProjectSummary:
    project_id: str
    name: str
    species: str
    palette: str
    width: int
    height: int
    frame_count: int
    fps: int
    updated_at: float
    modified_label: str
    path: Path


def default_projects_dir() -> Path:
    """作品库默认位置：当前用户的「文档/idiom的像素工厂/projects」。"""
    return Path.home() / "Documents" / "idiom的像素工厂" / "projects"


def default_export_dir() -> Path:
    """导出默认位置：当前用户的「图片/idiom的像素工厂」。"""
    return Path.home() / "Pictures" / "idiom的像素工厂"


class ProjectStore:
    def __init__(self, root: Path | str | None = None) -> None:
        self.root = Path(root) if root is not None else default_projects_dir()

    def _path(self, project_id: str) -> Path:
        if not project_id or any(ch in project_id for ch in r'\/:*?"<>|') or ".." in project_id:
            raise ProjectError("项目编号无效")
        return self.root / f"{project_id}{PROJECT_SUFFIX}"

    def _ensure_root(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)

    def save(self, document: PixelDocument) -> str:
        """保存或覆盖项目，返回项目编号。采用先写临时文件再替换的方式，防止半截文件。"""
        try:
            self._ensure_root()
            if not document.project_id:
                stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
                document.project_id = f"pxf-{stamp}-{uuid.uuid4().hex[:6]}"
            path = self._path(document.project_id)
            data = document.to_dict()
            data["project_id"] = document.project_id
            data["updated_at"] = datetime.now().isoformat(timespec="microseconds")
            tmp = path.with_suffix(PROJECT_SUFFIX + ".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, separators=(",", ": ")), encoding="utf-8")
            os.replace(tmp, path)
            return document.project_id
        except (OSError, ValueError) as exc:
            raise ProjectError(f"保存失败：{exc}") from exc

    def load(self, project_id: str) -> PixelDocument:
        path = self._path(project_id)
        if not path.exists():
            raise ProjectError("找不到这个作品，可能已经被删除或移动。")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            document = PixelDocument.from_dict(data)
            document.project_id = project_id
            return document
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            raise ProjectError(f"无法打开作品：{exc}") from exc

    def delete(self, project_id: str) -> None:
        path = self._path(project_id)
        if not path.exists():
            return
        try:
            path.unlink()
            # 清理可能存在的临时文件
            tmp = path.with_suffix(PROJECT_SUFFIX + ".tmp")
            if tmp.exists():
                tmp.unlink()
        except OSError as exc:
            raise ProjectError(f"删除失败：{exc}") from exc

    def list_projects(self) -> list[ProjectSummary]:
        if not self.root.exists():
            return []
        summaries: list[ProjectSummary] = []
        for path in self.root.glob(f"*{PROJECT_SUFFIX}"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                document = PixelDocument.from_dict(data)
                stat = path.stat()
                # 优先使用文件内容里的保存时间，方便跨时区一致显示
                saved_at = data.get("updated_at")
                timestamp = datetime.fromisoformat(saved_at).timestamp() if saved_at else stat.st_mtime
                frame = document.frames[0]
                summaries.append(
                    ProjectSummary(
                        project_id=path.stem,
                        name=document.name,
                        species=document.species,
                        palette=document.palette,
                        width=document.width,
                        height=document.height,
                        frame_count=len(document.frames),
                        fps=document.fps,
                        updated_at=timestamp,
                        modified_label=_format_time(timestamp),
                        path=path,
                    )
                )
            except (OSError, ValueError, json.JSONDecodeError):
                # 损坏或非本应用的文件不显示，也不去改动它，避免丢失用户数据。
                continue
        summaries.sort(key=lambda item: item.updated_at, reverse=True)
        return summaries


def _format_time(timestamp: float) -> str:
    dt = datetime.fromtimestamp(timestamp)
    now = datetime.now()
    if dt.date() == now.date():
        return f"今天 {dt:%H:%M}"
    if dt.year == now.year:
        return f"{dt.month}月{dt.day}日 {dt:%H:%M}"
    return f"{dt.year}年{dt.month}月{dt.day}日"


__all__ = [
    "PROJECT_SUFFIX",
    "ProjectError",
    "ProjectStore",
    "ProjectSummary",
    "default_export_dir",
    "default_projects_dir",
]
