"""像素帧与创作项目：纯 Python 数据模型，带可撤销的历史记录。"""

from __future__ import annotations

from dataclasses import dataclass, field
import copy
import re
from typing import Any, Iterable

from .. import FILE_FORMAT, FILE_VERSION

MAX_FRAMES = 48
HISTORY_LIMIT = 80
FPS_MIN = 1
FPS_MAX = 24
DEFAULT_FPS = 6
MAX_CANVAS = 256

_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def normalize_color(color: str | None) -> str | None:
    """None 或透明色记作 None；其余规范成大写 #RRGGBB。"""
    if color is None:
        return None
    if not isinstance(color, str):
        raise ValueError("颜色必须是 #RRGGBB 字符串或 None")
    if color.upper() in {"TRANSPARENT", "NONE", ""}:
        return None
    if not _HEX_RE.fullmatch(color):
        raise ValueError(f"无法识别的颜色：{color!r}")
    return color.upper()


@dataclass
class PixelFrame:
    """一格一格的像素帧；cells 按行存放，透明格为 None，其余为 #RRGGBB。"""

    width: int
    height: int
    cells: list[str | None]

    def __post_init__(self) -> None:
        if not (1 <= self.width <= MAX_CANVAS and 1 <= self.height <= MAX_CANVAS):
            raise ValueError("画布尺寸超出范围")
        if len(self.cells) != self.width * self.height:
            raise ValueError("像素数量与画布尺寸不匹配")
        self.cells = [normalize_color(color) for color in self.cells]

    @classmethod
    def transparent(cls, width: int, height: int) -> "PixelFrame":
        return cls(width, height, [None] * (width * height))

    def copy(self) -> "PixelFrame":
        return PixelFrame(self.width, self.height, self.cells.copy())

    def get(self, x: int, y: int) -> str | None:
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.cells[y * self.width + x]
        return None

    def set(self, x: int, y: int, color: str | None) -> bool:
        """直接设置一格，返回是否真的发生变化；不负责撤销记录。"""
        if not (0 <= x < self.width and 0 <= y < self.height):
            return False
        color = normalize_color(color)
        index = y * self.width + x
        if self.cells[index] == color:
            return False
        self.cells[index] = color
        return True

    def is_blank(self) -> bool:
        return all(cell is None for cell in self.cells)

    def non_empty_bounds(self) -> tuple[int, int, int, int] | None:
        """返回非透明像素的包围盒 (left, top, right, bottom)，全透明返回 None。"""
        left, top, right, bottom = self.width, self.height, -1, -1
        for y in range(self.height):
            for x in range(self.width):
                if self.cells[y * self.width + x] is not None:
                    left = min(left, x)
                    top = min(top, y)
                    right = max(right, x)
                    bottom = max(bottom, y)
        if right < left:
            return None
        return left, top, right, bottom

    def to_list(self) -> list[str | None]:
        return self.cells.copy()


@dataclass
class _Snapshot:
    label: str
    frames: list[PixelFrame]
    fps: int
    current_frame: int


@dataclass
class PixelDocument:
    """一个角色作品：若干动画帧、帧率、名字、来源种子和色盘。"""

    name: str
    species: str
    seed: int
    palette: str
    width: int
    height: int
    frames: list[PixelFrame]
    fps: int = DEFAULT_FPS
    current_frame: int = 0
    project_id: str = ""
    _undo: list[_Snapshot] = field(default_factory=list, repr=False, compare=False, init=False)
    _redo: list[_Snapshot] = field(default_factory=list, repr=False, compare=False, init=False)

    def __post_init__(self) -> None:
        if not self.frames:
            self.frames = [PixelFrame.transparent(self.width, self.height)]
        if any(frame.width != self.width or frame.height != self.height for frame in self.frames):
            raise ValueError("所有帧必须使用同一画布尺寸")
        self.fps = max(FPS_MIN, min(FPS_MAX, int(self.fps)))
        self.current_frame = max(0, min(int(self.current_frame), len(self.frames) - 1))
        self.seed = int(self.seed) % 1_000_000

    # ---------- 历史记录 ----------

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    @property
    def undo_label(self) -> str:
        return self._undo[-1].label if self._undo else ""

    @property
    def redo_label(self) -> str:
        return self._redo[-1].label if self._redo else ""

    def _snapshot(self, label: str) -> _Snapshot:
        return _Snapshot(label, [frame.copy() for frame in self.frames], self.fps, self.current_frame)

    def _restore(self, snapshot: _Snapshot) -> None:
        self.frames = [frame.copy() for frame in snapshot.frames]
        self.fps = snapshot.fps
        self.current_frame = max(0, min(snapshot.current_frame, len(self.frames) - 1))

    def checkpoint(self, label: str) -> None:
        """在改动前调用：保存当前状态，并清空重做历史。"""
        self._undo.append(self._snapshot(label))
        if len(self._undo) > HISTORY_LIMIT:
            self._undo = self._undo[-HISTORY_LIMIT:]
        self._redo.clear()

    def undo(self) -> bool:
        if not self._undo:
            return False
        current = self._snapshot(self._undo[-1].label)
        entry = self._undo.pop()
        self._restore(entry)
        self._redo.append(current)
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        entry = self._redo.pop()
        current = self._snapshot(entry.label)
        self._restore(entry)
        self._undo.append(current)
        return True

    # ---------- 基本绘制 ----------

    @property
    def current(self) -> PixelFrame:
        return self.frames[self.current_frame]

    def get_pixel(self, x: int, y: int, frame_index: int | None = None) -> str | None:
        index = self.current_frame if frame_index is None else frame_index
        return self.frames[index].get(x, y)

    def paint(self, x: int, y: int, color: str | None, frame_index: int | None = None) -> bool:
        """设置当前帧（或指定帧）的一格，不自动记录历史。"""
        index = self.current_frame if frame_index is None else frame_index
        return self.frames[index].set(x, y, color)

    def paint_stroke_cell(
        self,
        x: int,
        y: int,
        color: str | None,
        *,
        mirror: bool = False,
        frame_index: int | None = None,
    ) -> bool:
        """画一格；mirror=True 时同时画左右对称的另一格。"""
        changed = self.paint(x, y, color, frame_index)
        if mirror:
            changed = self.paint(self.width - 1 - x, y, color, frame_index) or changed
        return changed

    def flood_fill(
        self,
        x: int,
        y: int,
        color: str | None,
        *,
        frame_index: int | None = None,
        record: bool = True,
    ) -> bool:
        """把与 (x,y) 四向相连的同色区域全部换成 color。"""
        index = self.current_frame if frame_index is None else frame_index
        frame = self.frames[index]
        if not (0 <= x < self.width and 0 <= y < self.height):
            return False
        new_color = normalize_color(color)
        target = frame.get(x, y)
        if target == new_color:
            return False
        if record:
            self.checkpoint("油漆桶填充")
        stack = [(x, y)]
        while stack:
            px, py = stack.pop()
            if not (0 <= px < self.width and 0 <= py < self.height):
                continue
            pos = py * self.width + px
            if frame.cells[pos] != target:
                continue
            frame.cells[pos] = new_color
            stack.extend(((px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1)))
        return True

    def clear_current_frame(self, *, record: bool = True) -> bool:
        frame = self.current
        if frame.is_blank():
            return False
        if record:
            self.checkpoint("清空当前帧")
        self.frames[self.current_frame] = PixelFrame.transparent(self.width, self.height)
        return True

    # ---------- 动画帧操作 ----------

    def _select_frame(self, index: int) -> None:
        self.current_frame = max(0, min(index, len(self.frames) - 1))

    def select_frame(self, index: int) -> bool:
        """切换当前帧（界面状态，不进入撤销历史）。"""
        if not 0 <= index < len(self.frames):
            return False
        self.current_frame = index
        return True

    def add_frame(self, *, duplicate: bool = False, record: bool = True) -> int | None:
        """在当前帧后插入一个空白帧或当前帧的副本。"""
        if len(self.frames) >= MAX_FRAMES:
            return None
        if record:
            self.checkpoint("复制当前帧" if duplicate else "新建空白帧")
        frame = self.current.copy() if duplicate else PixelFrame.transparent(self.width, self.height)
        insert_at = self.current_frame + 1
        self.frames.insert(insert_at, frame)
        self.current_frame = insert_at
        return insert_at

    def delete_frame(self, index: int | None = None, *, record: bool = True) -> bool:
        index = self.current_frame if index is None else index
        if len(self.frames) <= 1 or not (0 <= index < len(self.frames)):
            return False
        if record:
            self.checkpoint("删除动画帧")
        del self.frames[index]
        self._select_frame(min(index, len(self.frames) - 1))
        return True

    def move_frame(self, direction: int, index: int | None = None, *, record: bool = True) -> bool:
        """direction=-1 前移，+1 后移。"""
        index = self.current_frame if index is None else index
        target = index + (-1 if direction < 0 else 1)
        if not (0 <= index < len(self.frames) and 0 <= target < len(self.frames)):
            return False
        if record:
            self.checkpoint("调整帧顺序")
        self.frames[index], self.frames[target] = self.frames[target], self.frames[index]
        if self.current_frame == index:
            self.current_frame = target
        elif self.current_frame == target:
            self.current_frame = index
        return True

    def set_fps(self, fps: int, *, record: bool = True) -> bool:
        fps = max(FPS_MIN, min(FPS_MAX, int(fps)))
        if fps == self.fps:
            return False
        if record:
            self.checkpoint("调整动画帧率")
        self.fps = fps
        return True

    def append_frames(self, frames: Iterable[PixelFrame], label: str = "添加动画模板") -> bool:
        new_frames = [frame.copy() for frame in frames]
        if not new_frames:
            return False
        if any(frame.width != self.width or frame.height != self.height for frame in new_frames):
            raise ValueError("追加的帧与当前画布尺寸不一致")
        if len(self.frames) + len(new_frames) > MAX_FRAMES:
            return False
        self.checkpoint(label)
        first_new = len(self.frames)
        self.frames.extend(new_frames)
        self.current_frame = first_new
        return True

    def replace_animation_frames(self, frames: list[PixelFrame], label: str) -> bool:
        """用一组动作模板替换当前所有帧；可通过撤销恢复原来的动画。"""
        if not frames or len(frames) > MAX_FRAMES:
            return False
        if any(frame.width != self.width or frame.height != self.height for frame in frames):
            raise ValueError("动作帧与当前画布尺寸不一致")
        self.checkpoint(label)
        self.frames = [frame.copy() for frame in frames]
        self.current_frame = 0
        return True

    # ---------- 序列化 ----------

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": FILE_FORMAT,
            "version": FILE_VERSION,
            "name": self.name,
            "species": self.species,
            "seed": self.seed,
            "palette": self.palette,
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "current_frame": self.current_frame,
            "frames": [frame.to_list() for frame in self.frames],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PixelDocument":
        if not isinstance(data, dict):
            raise ValueError("项目文件格式不正确")
        if data.get("format") != FILE_FORMAT:
            raise ValueError("这不是 idiom的像素工厂 的项目文件")
        if data.get("version") != FILE_VERSION:
            raise ValueError("项目文件版本暂不受支持")
        try:
            width = int(data["width"])
            height = int(data["height"])
            raw_frames = data["frames"]
            if not isinstance(raw_frames, list) or not raw_frames:
                raise ValueError("项目里没有可用的动画帧")
            frames = []
            for cells in raw_frames:
                if not isinstance(cells, list):
                    raise ValueError("动画帧数据不正确")
                frames.append(PixelFrame(width, height, list(cells)))
            return cls(
                name=str(data.get("name") or "未命名角色"),
                species=str(data.get("species") or "cat"),
                seed=int(data.get("seed") or 0),
                palette=str(data.get("palette") or "mint"),
                width=width,
                height=height,
                frames=frames,
                fps=int(data.get("fps", DEFAULT_FPS)),
                current_frame=int(data.get("current_frame", 0)),
                project_id=str(data.get("project_id") or ""),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"项目文件无法读取：{exc}") from exc


__all__ = [
    "DEFAULT_FPS",
    "FPS_MAX",
    "FPS_MIN",
    "HISTORY_LIMIT",
    "MAX_FRAMES",
    "PixelDocument",
    "PixelFrame",
    "normalize_color",
]
