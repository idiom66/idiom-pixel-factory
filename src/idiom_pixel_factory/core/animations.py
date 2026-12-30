"""纯本地的小动画模板：把当前帧整体移动一两个像素，做出弹跳、摇摆和呼吸。"""

from __future__ import annotations

from .models import PixelFrame


ANIMATION_PRESETS: tuple[tuple[str, str], ...] = (
    ("bounce", "弹跳"),
    ("sway", "摇摆"),
    ("breathe", "呼吸"),
)
ANIMATION_LABELS = dict(ANIMATION_PRESETS)


def shift_frame(frame: PixelFrame, dx: int = 0, dy: int = 0) -> PixelFrame:
    """平移整帧，超出画布的部分会被裁剪。"""
    if dx == 0 and dy == 0:
        return frame.copy()
    out = PixelFrame.transparent(frame.width, frame.height)
    for y in range(frame.height):
        ny = y + dy
        if not 0 <= ny < frame.height:
            continue
        for x in range(frame.width):
            nx = x + dx
            if 0 <= nx < frame.width:
                out.cells[ny * frame.width + nx] = frame.cells[y * frame.width + x]
    return out


def _available_shift(frame: PixelFrame, dx: int, dy: int) -> tuple[int, int]:
    """尽量不裁掉角色：根据画面留白限制实际平移量。"""
    bounds = frame.non_empty_bounds()
    if bounds is None:
        return 0, 0
    left, top, right, bottom = bounds
    dx = max(-left, min(dx, frame.width - 1 - right))
    dy = max(-top, min(dy, frame.height - 1 - bottom))
    return dx, dy


def build_animation_frames(frame: PixelFrame, preset: str) -> list[PixelFrame]:
    """从一张静态帧生成一组循环播放的动作帧（包含原始帧）。"""
    if preset not in ANIMATION_LABELS:
        raise ValueError(f"未知的动作模板：{preset!r}")
    base = frame.copy()
    unit = max(1, frame.width // 32)

    def moved(dx: int, dy: int) -> PixelFrame:
        real_dx, real_dy = _available_shift(frame, dx * unit, dy * unit)
        return shift_frame(frame, real_dx, real_dy)

    if preset == "bounce":
        # 起跳、到达最高点、落回。上行步长会被画布顶部留白自动限制。
        frames = [base, moved(0, -1), moved(0, -2), moved(0, -1)]
    elif preset == "sway":
        frames = [base, moved(-1, 0), base.copy(), moved(1, 0)]
    else:  # breathe
        frames = [base, moved(0, -1), base.copy()]

    # 如果画面太满，某个方向动不了，出现相邻重复帧则去掉多余帧。
    deduped: list[PixelFrame] = []
    for item in frames:
        if not deduped or item.cells != deduped[-1].cells:
            deduped.append(item)
    # 首尾相同也只在循环需要时保留；简单保留原序列，保证时长感。
    if len(deduped) < 2:
        # 极端情况：完全没有留白，用一次轻量的左右翻转做呼吸式摆动。
        flipped = PixelFrame(frame.width, frame.height, [frame.cells[y * frame.width + (frame.width - 1 - x)] for y in range(frame.height) for x in range(frame.width)])
        return [base, flipped]
    return deduped


__all__ = ["ANIMATION_LABELS", "ANIMATION_PRESETS", "build_animation_frames", "shift_frame"]
