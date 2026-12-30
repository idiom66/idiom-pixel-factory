"""本地像素角色生成器。

所有角色都在这里用几何图形逐格画出来：椭圆是脑袋，直线和圆点是尾巴，
一组组小色块组成眼睛、腮红和配饰。没有联网请求，也没有加载外部图片。
同一个「物种 + 配色 + 种子」会重现同一个角色。
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import random
from typing import Iterable

from .models import PixelFrame
from .palettes import Palette, get_palette


@dataclass(frozen=True)
class Species:
    id: str
    name: str
    tagline: str
    traits: tuple[str, ...]


SPECIES: tuple[Species, ...] = (
    Species("cat", "小猫", "软乎乎的灵感捕手", ("好奇心旺盛", "喜欢晒太阳", "走路悄无声息")),
    Species("fox", "狐狸", "机灵的小火苗", ("鬼点子很多", "外冷内热", "收藏亮晶晶的东西")),
    Species("robot", "机器人", "会发光的小铁皮", ("说话一板一眼", "偷偷喜欢花", "电量永远满格")),
    Species("wizard", "魔法师", "把星星装进口袋", ("念错咒语也没关系", "喜欢熬夜看星星", "口袋里总有糖")),
    Species("mushroom", "蘑菇精灵", "森林里的小伞房", ("雨后特别精神", "慢热但很可靠", "喜欢听叶子聊天")),
    Species("dino", "小恐龙", "走路带风的小尾巴", ("勇敢又黏人", "吃饭第一名", "开心会摇尾巴")),
)
SPECIES_BY_ID: dict[str, Species] = {species.id: species for species in SPECIES}

CANVAS_SIZES: tuple[tuple[int, str], ...] = ((16, "迷你 · 16×16"), (32, "经典 · 32×32"), (64, "双倍 · 64×64"))
DEFAULT_SIZE = 32

ACCESSORIES: tuple[str, ...] = ("none", "bow", "flower", "star", "scarf", "leaf")
ACCESSORY_LABELS = {
    "none": "没有配饰",
    "bow": "蝴蝶结",
    "flower": "小花",
    "star": "星星发夹",
    "scarf": "小围巾",
    "leaf": "小嫩芽",
}
EXPRESSIONS: tuple[str, ...] = ("open", "happy", "wink", "sparkle")

NAME_PREFIXES = (
    "薄荷", "焦糖", "奶油", "星尘", "软糖", "海盐", "云朵", "栗子",
    "柚子", "蜜桃", "苏打", "月光", "葡萄", "草莓", "可可", "蜜瓜",
    "柠檬", "抹茶", "蓝莓", "牛乳", "南瓜", "麦芽", "桃子", "银河",
)
NAME_SUFFIXES = (
    "布丁", "团子", "泡泡", "麻薯", "软糖", "小饼", "汽水", "泡芙",
    "奶盖", "铃铛", "棉花", "果冻", "吐司", "绒球", "雪球", "星星",
    "露珠", "小豆", "年糕", "曲奇", "小圆", "飞船", "松饼", "甜筒",
)

# 32×32 的基础画布。每个位置存一个颜色角色名，最后按色盘换成真实颜色。
_W = _H = 32


def _ellipse(cx: float, cy: float, rx: float, ry: float) -> set[tuple[int, int]]:
    """返回椭圆覆盖的像素格（以像素中心判断），画布固定 32×32。"""
    if rx <= 0 or ry <= 0:
        return set()
    result: set[tuple[int, int]] = set()
    for y in range(_H):
        py = y + 0.5 - cy
        for x in range(_W):
            px = x + 0.5 - cx
            if (px / rx) ** 2 + (py / ry) ** 2 <= 1.0000001:
                result.add((x, y))
    return result


def _rect(x0: int, y0: int, x1: int, y1: int) -> set[tuple[int, int]]:
    return {(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1) if 0 <= x < _W and 0 <= y < _H}


def _rrect(x0: float, y0: float, x1: float, y1: float, radius: float) -> set[tuple[int, int]]:
    """圆角矩形，边界使用像素格编号（包含 x1、y1 所在的格）。"""
    result: set[tuple[int, int]] = set()
    radius = max(0.0, min(radius, (x1 - x0 + 1) / 2, (y1 - y0 + 1) / 2))
    left = x0 + 0.5 + radius
    right = x1 + 0.5 - radius
    top = y0 + 0.5 + radius
    bottom = y1 + 0.5 - radius
    for y in range(_H):
        py = y + 0.5
        if not (y0 + 0.5 - 0.01 <= py <= y1 + 0.5 + 0.01):
            continue
        for x in range(_W):
            px = x + 0.5
            if not (x0 + 0.5 - 0.01 <= px <= x1 + 0.5 + 0.01):
                continue
            cx = min(max(px, left), right)
            cy = min(max(py, top), bottom)
            if (px - cx) ** 2 + (py - cy) ** 2 <= radius * radius + 0.000001:
                result.add((x, y))
    return result


def _polygon(points: Iterable[tuple[float, float]]) -> set[tuple[int, int]]:
    """按像素中心做点在多边形内判断（奇偶填充）。"""
    pts = list(points)
    result: set[tuple[int, int]] = set()
    for y in range(_H):
        py = y + 0.5
        for x in range(_W):
            px = x + 0.5
            inside = False
            j = len(pts) - 1
            for i in range(len(pts)):
                xi, yi = pts[i]
                xj, yj = pts[j]
                if (yi > py) != (yj > py):
                    cross = (xj - xi) * (py - yi) / (yj - yi) + xi
                    if px < cross:
                        inside = not inside
                j = i
            if inside:
                result.add((x, y))
    return result


def _bezier(p0: tuple[float, float], p1: tuple[float, float], p2: tuple[float, float], radius: float) -> set[tuple[int, int]]:
    """沿二次贝塞尔曲线撒一串圆点，形成尾巴、手臂等圆润的曲线。"""
    result: set[tuple[int, int]] = set()
    steps = 80
    r2 = radius * radius
    for step in range(steps + 1):
        t = step / steps
        u = 1 - t
        cx = u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0]
        cy = u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]
        for y in range(max(0, int(cy - radius) - 1), min(_H, int(cy + radius) + 2)):
            for x in range(max(0, int(cx - radius) - 1), min(_W, int(cx + radius) + 2)):
                if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= r2 + 0.000001:
                    result.add((x, y))
    return result


def _mirror(mask: set[tuple[int, int]]) -> set[tuple[int, int]]:
    return {(_W - 1 - x, y) for x, y in mask}


def _star_polygon(cx: float, cy: float, outer: float, inner: float, spokes: int = 5) -> list[tuple[float, float]]:
    points = []
    for i in range(spokes * 2):
        angle = -math.pi / 2 + i * math.pi / spokes
        radius = outer if i % 2 == 0 else inner
        points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
    return points


class _Art:
    """32×32 的角色草图，格子里写的是颜色角色（body、ink 等）。"""

    def __init__(self) -> None:
        self.cells: list[str | None] = [None] * (_W * _H)

    def set(self, x: int, y: int, role: str | None) -> None:
        if 0 <= x < _W and 0 <= y < _H:
            self.cells[y * _W + x] = role

    def get(self, x: int, y: int) -> str | None:
        if 0 <= x < _W and 0 <= y < _H:
            return self.cells[y * _W + x]
        return None

    def paint_mask(self, mask: Iterable[tuple[int, int]], role: str) -> None:
        for x, y in mask:
            self.set(x, y, role)

    def part(self, mask: set[tuple[int, int]], fill: str, outline: str | None = "ink") -> None:
        """先描一圈外面的轮廓，再填入颜色。轮廓会压在前面的图层上。"""
        if not mask:
            return
        if outline:
            border: set[tuple[int, int]] = set()
            for x, y in mask:
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)):
                    nx, ny = x + dx, y + dy
                    if (nx, ny) not in mask and 0 <= nx < _W and 0 <= ny < _H:
                        border.add((nx, ny))
            self.paint_mask(border, outline)
        self.paint_mask(mask, fill)

    def stamp(self, rows: tuple[str, ...], left: int, top: int, roles: dict[str, str]) -> None:
        """把一个小型字符画盖到画布上。'.' 表示跳过，只绘制 roles 里列出的符号。"""
        for dy, row in enumerate(rows):
            for dx, symbol in enumerate(row):
                if symbol in roles:
                    self.set(left + dx, top + dy, roles[symbol])

    def box(self, x0: int, y0: int, x1: int, y1: int, role: str) -> None:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.set(x, y, role)

    def to_frame(self, palette: Palette) -> PixelFrame:
        cells = [palette.color_for_role(role) if role else None for role in self.cells]
        return PixelFrame(_W, _H, cells)


def _px(a: _Art, x: int, y: int, role: str) -> None:
    a.set(x, y, role)


def _draw_eye_pair(a: _Art, style: str, *, y: int = 14, eye: str = "ink", shine: str = "highlight") -> None:
    """按像素画小表情；右眼总是左眼关于画布中线的镜像。"""
    if style == "open":
        pattern = {(11, y): eye, (12, y): eye, (11, y + 1): eye, (12, y + 1): eye, (11, y): shine}
        for (x, yy), role in pattern.items():
            _px(a, x, yy, role)
            _px(a, 31 - x, yy, role)
    elif style == "happy":
        points = {(11, y): eye, (10, y + 1): eye, (12, y + 1): eye}
        for (x, yy), role in points.items():
            _px(a, x, yy, role)
            _px(a, 31 - x, yy, role)
    elif style == "sparkle":
        top = y - 1
        # 亮晶晶的大眼睛：3×3 的深色眼廓里放两格高光。
        for dy in range(3):
            for dx in range(3):
                _px(a, 10 + dx, top + dy, eye)
                _px(a, 21 - dx, top + dy, eye)
        for x, yy, role in ((10, top, shine), (11, top + 1, shine), (12, top + 1, eye), (12, top + 2, shine)):
            _px(a, x, yy, role)
            _px(a, 31 - x, yy, role)
        _px(a, 11, top, shine)
        _px(a, 20, top, shine)
    elif style == "wink":
        # 左眼睁开，右眼眯成小弧线。
        for dx, dy, role in ((11, y, eye), (12, y, eye), (11, y + 1, eye), (12, y + 1, eye), (11, y, shine)):
            _px(a, dx, dy, role)
        for dx, dy in ((20, y), (21, y + 1), (19, y + 1)):
            _px(a, dx, dy, eye)


def _draw_smile(a: _Art, x: int, y: int, role: str = "ink") -> None:
    """三像素的小微笑：两头上扬，中间向下。"""
    for dx, dy in ((-1, 0), (0, 1), (1, 1), (2, 0)):
        _px(a, x + dx, y + dy, role)


def _draw_bow(a: _Art, cx: int, cy: int) -> None:
    stamp = (
        ".AA.AA.",
        "AAAAAAA",
        "AAABAAA",
        "AAAAAAA",
        ".AA.AA.",
    )
    # 先画轮廓再填色：轮廓由字符画的掩膜推导。
    mask = {(cx - 3 + dx, cy - 2 + dy) for dy, row in enumerate(stamp) for dx, ch in enumerate(row) if ch != "."}
    a.part(mask, "accent", "ink")
    a.stamp(stamp, cx - 3, cy - 2, {"A": "accent", "B": "accent2"})


def _draw_flower(a: _Art, cx: int, cy: int) -> None:
    stamp = (
        "..A.A..",
        ".AAAAA.",
        "AABABAA",
        ".AAAAA.",
        "..A.A..",
    )
    mask = {(cx - 3 + dx, cy - 2 + dy) for dy, row in enumerate(stamp) for dx, ch in enumerate(row) if ch != "."}
    a.part(mask, "accent", "ink")
    a.stamp(stamp, cx - 3, cy - 2, {"A": "accent", "B": "accent2"})


def _draw_star(a: _Art, cx: int, cy: int) -> None:
    mask = _polygon(_star_polygon(cx + 0.5, cy + 0.5, 4.4, 2.0))
    a.part(mask, "accent2", "ink")
    # 中心一点亮光，让星星看起来会闪。
    _px(a, cx, cy, "highlight")


def _draw_sprout(a: _Art, x: int, y: int) -> None:
    """从 (x,y) 往上冒出的一根小嫩芽；x 是茎的中心列附近。"""
    stem = _rect(x - 1, y - 4, x, y)
    a.part(stem, "shade", "ink")
    left_leaf = _ellipse(x - 3.2, y - 5.2, 3.1, 1.8)
    right_leaf = _ellipse(x + 3.4, y - 6.4, 3.1, 1.8)
    a.part(left_leaf, "accent2", "ink")
    a.part(right_leaf, "accent2", "ink")
    # 叶子的中脉
    for dx in (-4, -3, -2):
        _px(a, x + dx, y - 5, "shade")
    for dx in (2, 3, 4):
        _px(a, x + dx, y - 6, "shade")


def _draw_scarf(a: _Art, top: int, half_width: int) -> None:
    band = _rrect(16 - half_width, top, 15 + half_width, top + 2, 1.0)
    tail = _rrect(16 + half_width - 3, top + 1, 16 + half_width + 1, top + 6, 1.0)
    mask = band | tail
    a.part(mask, "accent", "ink")
    # 围巾上的一条亮色织纹
    for x in range(16 - half_width + 2, 16 + half_width - 1):
        _px(a, x, top + 1, "accent2")
    for y in range(top + 3, top + 6):
        _px(a, 16 + half_width - 1, y, "accent2")


def _tail_mask(points: tuple[tuple[float, float], tuple[float, float], tuple[float, float]], radius: float) -> set[tuple[int, int]]:
    return _bezier(points[0], points[1], points[2], radius)


# ---------------------------------------------------------------------------
# 各物种的绘制函数
# ---------------------------------------------------------------------------


def _build_cat(a: _Art, rng: random.Random, accessory: str, expression: str, pattern: int) -> None:
    # 尾巴从身体后面绕出来，两种卷法随机选。
    if rng.random() < 0.55:
        end = (28.0, 18.4)
        tip = _ellipse(end[0], end[1], 2.0, 2.0)
        tail = _tail_mask(((20.0, 26.8), (30.5, 29.0), end), 2.25)
    else:
        end = (27.5, 21.0)
        tip = _ellipse(end[0] + 0.6, end[1] + 0.2, 2.0, 2.0)
        tail = _tail_mask(((20.0, 27.0), (28.5, 28.4), end), 2.2)
    a.part(tail, "body", "ink")
    a.paint_mask(tip & tail, "accent2" if pattern == 2 else "light")

    # 小手、身体、脚丫、肚皮
    arms = _ellipse(10.4, 25.6, 2.0, 2.9) | _mirror(_ellipse(10.4, 25.6, 2.0, 2.9))
    a.part(arms, "body", "ink")
    a.part(_ellipse(16.0, 25.4, 5.9, 5.0), "body", "ink")
    a.paint_mask(_ellipse(16.0, 26.1, 3.3, 3.5), "highlight" if pattern == 1 else "light")
    feet = _ellipse(12.0, 29.5, 2.4, 1.5) | _mirror(_ellipse(12.0, 29.5, 2.4, 1.5))
    a.part(feet, "body", "ink")

    # 尖尖的猫耳朵
    ear_left = _polygon(((7.1, 11.6), (8.0, 3.5), (13.9, 8.0)))
    ears = ear_left | _mirror(ear_left)
    a.part(ears, "body", "ink")
    inner_left = _polygon(((9.1, 10.3), (9.5, 6.2), (12.2, 8.6)))
    a.paint_mask(inner_left | _mirror(inner_left), "blush" if pattern != 1 else "accent2")

    # 大脑袋和软乎乎的脸颊
    a.part(_ellipse(16.0, 14.5, 10.1, 8.2), "body", "ink")
    cheeks = _rect(8, 17, 9, 17) | _mirror(_rect(8, 17, 9, 17))
    a.paint_mask(cheeks, "blush")
    if pattern == 1:
        # 浅浅的腮红下面再加一格，看起来更害羞。
        a.paint_mask(_rect(8, 18, 8, 18) | _mirror(_rect(8, 18, 8, 18)), "blush")

    _draw_eye_pair(a, expression)
    # 粉色的小鼻子 + 两瓣小嘴
    _px(a, 15, 17, "blush")
    _px(a, 16, 17, "blush")
    _px(a, 15, 18, "ink")
    _px(a, 16, 18, "ink")
    _draw_smile(a, 15, 19, "ink")

    if accessory == "scarf":
        _draw_scarf(a, 20, 6)
    elif accessory == "bow":
        _draw_bow(a, 23, 7)
    elif accessory == "flower":
        _draw_flower(a, 23, 8)
    elif accessory == "star":
        _draw_star(a, 22, 8)
    elif accessory == "leaf":
        _draw_sprout(a, 16, 8)


def _build_fox(a: _Art, rng: random.Random, accessory: str, expression: str, pattern: int) -> None:
    # 标志性的大尾巴，尾尖是浅色的。
    end = (26.2, 17.2)
    tail = _tail_mask(((19.0, 27.0), (32.4, 28.2), end), 3.1)
    a.part(tail, "body", "ink")
    tip = _ellipse(end[0], end[1], 3.2, 3.2) & tail
    a.paint_mask(tip, "accent2" if pattern == 2 else "light")

    arms = _ellipse(10.2, 25.7, 2.0, 2.7) | _mirror(_ellipse(10.2, 25.7, 2.0, 2.7))
    a.part(arms, "body", "ink")
    a.part(_ellipse(16.0, 25.5, 5.6, 4.9), "body", "ink")
    a.paint_mask(_ellipse(16.0, 26.2, 3.0, 3.3), "highlight" if pattern == 1 else "light")
    feet = _ellipse(12.1, 29.5, 2.3, 1.5) | _mirror(_ellipse(12.1, 29.5, 2.3, 1.5))
    a.part(feet, "shade", "ink")

    # 狐狸的大耳朵（比小猫更高更尖）
    ear_left = _polygon(((5.7, 13.0), (6.7, 2.6), (14.3, 7.7)))
    a.part(ear_left | _mirror(ear_left), "body", "ink")
    inner_left = _polygon(((8.0, 10.9), (8.5, 5.2), (12.0, 8.2)))
    a.paint_mask(inner_left | _mirror(inner_left), "blush" if pattern != 1 else "shade")

    a.part(_ellipse(16.0, 15.0, 9.8, 7.7), "body", "ink")

    # 浅色的口鼻和脸颊
    muzzle = _ellipse(16.0, 19.2, 4.7, 2.9) | _ellipse(10.6, 18.2, 3.2, 2.3) | _mirror(_ellipse(10.6, 18.2, 3.2, 2.3))
    # 只保留头部范围内的亮色块，避免盖住身体。
    a.paint_mask(muzzle & _ellipse(16.0, 15.0, 9.8, 7.7), "highlight" if pattern == 1 else "light")
    a.paint_mask(_rect(8, 18, 9, 18) | _mirror(_rect(8, 18, 9, 18)), "blush")

    _draw_eye_pair(a, expression)
    # 深色小鼻头
    nose = _rrect(15, 17, 16, 17, 0.6)
    a.paint_mask(nose, "ink")
    _draw_smile(a, 15, 20, "ink")

    if accessory == "scarf":
        _draw_scarf(a, 21, 6)
    elif accessory == "bow":
        _draw_bow(a, 23, 8)
    elif accessory == "flower":
        _draw_flower(a, 23, 8)
    elif accessory == "star":
        _draw_star(a, 22, 8)
    elif accessory == "leaf":
        _draw_sprout(a, 16, 8)


def _build_robot(a: _Art, rng: random.Random, accessory: str, expression: str, pattern: int) -> None:
    # 天线：一根短茎顶着一颗发光小球
    stem = _rrect(15, 4, 16, 8, 0.7)
    a.part(stem, "shade", "ink")
    ball = _ellipse(16.0, 3.5, 2.0, 2.0)
    a.part(ball, "accent2" if pattern == 2 else "accent", "ink")
    _px(a, 15, 3, "highlight")

    # 两侧的小耳朵
    ear = _rrect(4, 12, 7, 17, 1.4)
    ears = ear | _mirror(ear)
    a.part(ears, "accent2" if pattern == 1 else "accent", "ink")

    # 手臂和腿在身体后面
    arm = _rrect(6, 23, 10, 28, 2.0)
    a.part(arm | _mirror(arm), "shade", "ink")
    leg = _rrect(11, 28, 15, 31, 1.2)
    a.part(leg | _mirror(leg), "shade", "ink")

    # 圆圆方方的金属身体
    body = _rrect(10, 21, 21, 29, 3.0)
    a.part(body, "body", "ink")
    _px(a, 12, 22, "highlight")
    _px(a, 13, 22, "highlight")
    # 胸前的小屏幕和能量标记
    panel = _rrect(14, 23, 17, 26, 1.0)
    a.paint_mask(panel, "ink")
    stamp = (
        ".A.A.",
        "AAAAA",
        ".AAA.",
        "..A..",
    )
    if pattern == 1:
        stamp = (
            "..A..",
            ".AAA.",
            "AAAAA",
            ".AAA.",
        )
    elif pattern == 2:
        stamp = (
            "..AA.",
            ".AA..",
            ".AAA.",
            "..AA.",
        )
    a.stamp(stamp, 13, 23, {"A": "accent2"})

    # 大脑袋
    head = _rrect(7, 6, 24, 21, 4.6)
    a.part(head, "body", "ink")
    # 头顶高光，像一颗被擦亮的小铁皮
    a.paint_mask(_rect(11, 8, 13, 8), "highlight")
    screen = _rrect(9, 11, 22, 18, 2.0)
    a.paint_mask(screen, "ink")
    # 屏幕上的亮光眼睛
    if expression == "open":
        _draw_eye_pair(a, "open", y=13, eye="accent2", shine="highlight")
    elif expression == "happy":
        _draw_eye_pair(a, "happy", y=13, eye="accent2", shine="highlight")
    elif expression == "wink":
        _draw_eye_pair(a, "wink", y=13, eye="accent2", shine="highlight")
    else:
        _draw_eye_pair(a, "sparkle", y=13, eye="accent2", shine="highlight")
    # 屏幕上的腮红和嘴巴
    a.paint_mask(_rect(10, 16, 11, 16) | _mirror(_rect(10, 16, 11, 16)), "accent")
    if expression == "happy":
        _draw_smile(a, 15, 16, "accent2")
    else:
        a.paint_mask(_rect(15, 16, 16, 16), "accent2")

    if accessory == "scarf":
        _draw_scarf(a, 20, 6)
    elif accessory == "bow":
        _draw_bow(a, 23, 8)
    elif accessory == "flower":
        _draw_flower(a, 23, 9)
    elif accessory == "star":
        _draw_star(a, 22, 8)
    elif accessory == "leaf":
        _draw_sprout(a, 16, 8)


def _build_wizard(a: _Art, rng: random.Random, accessory: str, expression: str, pattern: int) -> None:
    # 长袍和垂下来的小袖子
    robe = _polygon(((11.3, 22.0), (20.7, 22.0), (24.7, 30.2), (7.3, 30.2)))
    a.part(robe, "body", "ink")
    # 袍子下摆的一圈装饰
    a.paint_mask(_rect(8, 29, 23, 29) & robe, "accent2")
    sleeve = _ellipse(9.3, 25.1, 2.2, 2.6)
    a.part(sleeve | _mirror(sleeve), "shade", "ink")
    hand = _ellipse(8.3, 27.6, 1.5, 1.5)
    a.part(hand | _mirror(hand), "light", "ink")
    # 袍子正中的小星光
    if pattern != 1:
        _px(a, 16, 25, "accent2")
        _px(a, 15, 26, "accent2")
        _px(a, 16, 26, "accent2")
        _px(a, 17, 26, "accent2")
        _px(a, 16, 27, "accent2")

    # 圆圆的脑袋
    a.part(_ellipse(16.0, 15.5, 7.3, 6.2), "light", "ink")
    cheeks = _rect(10, 18, 11, 18) | _mirror(_rect(10, 18, 11, 18))
    a.paint_mask(cheeks, "blush")
    _draw_eye_pair(a, expression, y=14)
    _draw_smile(a, 15, 20, "ink")
    if pattern == 2:
        # 帽檐下露出的两撮小鬓发
        a.paint_mask(_rect(8, 12, 8, 15) | _mirror(_rect(8, 12, 8, 15)), "shade")

    # 宽宽的帽檐
    brim = _ellipse(16.0, 10.1, 11.8, 2.9)
    # 尖帽：顶部往一侧轻轻歪过去
    cone = _polygon(((7.4, 10.0), (13.0, 4.1), (17.2, 1.6), (21.5, 2.7), (24.6, 10.0)))
    a.part(cone, "accent", "ink")
    # 帽子的星点和条纹
    stars = [(13, 6), (18, 4), (20, 7), (15, 8)] if pattern != 2 else [(12, 7), (17, 5), (19, 8)]
    for index, (sx, sy) in enumerate(stars):
        role = "accent2" if index % 2 == 0 else "highlight"
        _px(a, sx, sy, role)
        if index == 0:
            _px(a, sx + 1, sy, role)
            _px(a, sx, sy + 1, role)
            _px(a, sx + 1, sy + 1, role)
    a.part(brim, "accent", "ink")
    # 帽檐下缘一条深色花纹
    for x in range(9, 24, 3):
        _px(a, x, 11, "shade")

    if accessory == "scarf":
        _draw_scarf(a, 21, 6)
    elif accessory == "bow":
        _draw_bow(a, 23, 8)
    elif accessory == "flower":
        _draw_flower(a, 23, 9)
    elif accessory == "star":
        _draw_star(a, 23, 7)
    elif accessory == "leaf":
        _draw_sprout(a, 19, 5)


def _build_mushroom(a: _Art, rng: random.Random, accessory: str, expression: str, pattern: int) -> None:
    # 胖乎乎的菌柄就是它的身体
    stem = _ellipse(16.0, 25.2, 6.5, 7.0)
    a.part(stem, "light", "ink")
    # 底部阴影和两只小脚
    a.paint_mask(_rect(11, 29, 20, 29) & stem, "shade")
    feet = _ellipse(11.4, 29.8, 2.2, 1.4) | _mirror(_ellipse(11.4, 29.8, 2.2, 1.4))
    a.part(feet, "light", "ink")
    # 身体上的淡色小肚皮
    if pattern == 1:
        a.paint_mask(_ellipse(16.0, 27.8, 3.1, 2.0), "highlight")

    # 大伞盖
    cap = _ellipse(16.0, 12.2, 12.7, 9.5) & _rrect(2, 0, 29, 20, 2.0)
    a.part(cap, "accent", "ink")
    # 伞盖底部一圈稍深的颜色
    underside = _ellipse(16.0, 12.2, 12.7, 9.5) & _rect(5, 19, 26, 21)
    a.paint_mask(underside & cap, "shade")
    # 圆圆的奶白色斑点：随机分布但避免挤在边缘
    candidates = [(9, 8), (17, 6), (23, 10), (13, 13), (20, 15), (7, 14), (10, 16)]
    rng.shuffle(candidates)
    count = 5 if pattern == 2 else 4
    spots: set[tuple[int, int]] = set()
    for index, (sx, sy) in enumerate(candidates[:count]):
        size = 2.4 if index < 2 else 1.8
        if pattern == 2 and index == 0:
            size = 3.0
        spots |= _ellipse(sx + 0.5, sy + 0.5, size, size * 0.88)
    a.paint_mask((spots & cap) - underside, "highlight")

    # 菌柄上的脸
    _draw_eye_pair(a, expression, y=23)
    cheeks = _rect(10, 26, 11, 26) | _mirror(_rect(10, 26, 11, 26))
    a.paint_mask(cheeks, "blush")
    _draw_smile(a, 15, 26, "ink")

    if accessory == "scarf":
        _draw_scarf(a, 19, 6)
    elif accessory == "bow":
        _draw_bow(a, 23, 9)
    elif accessory == "flower":
        _draw_flower(a, 23, 10)
    elif accessory == "star":
        _draw_star(a, 22, 8)
    elif accessory == "leaf":
        # 蘑菇旁边冒出来的一株小嫩芽
        _draw_sprout(a, 27, 29)


def _build_dino(a: _Art, rng: random.Random, accessory: str, expression: str, pattern: int) -> None:
    # 带背刺的小尾巴
    end = (28.6, 22.0)
    tail = _tail_mask(((20.2, 26.2), (29.3, 29.5), end), 2.35)
    a.part(tail, "body", "ink")
    spike_role = "accent2" if pattern != 1 else "accent"
    # 尾巴上的小刺
    for cx, cy, r in ((28.8, 26.6, 1.6), (29.6, 23.3, 1.5)):
        tri = _polygon(((cx - 1.6, cy + 1.2), (cx + 0.2, cy - 2.0), (cx + 1.8, cy + 0.9))) & tail
        a.paint_mask(tri, spike_role)

    arms = _ellipse(10.3, 25.4, 1.9, 2.6) | _mirror(_ellipse(10.3, 25.4, 1.9, 2.6))
    a.part(arms, "body", "ink")
    a.part(_ellipse(16.0, 25.2, 6.0, 5.1), "body", "ink")
    a.paint_mask(_ellipse(16.0, 26.1, 3.5, 3.6), "light" if pattern != 1 else "highlight")
    feet = _ellipse(12.0, 29.5, 2.5, 1.6) | _mirror(_ellipse(12.0, 29.5, 2.5, 1.6))
    a.part(feet, "shade", "ink")

    # 头顶的三枚小背刺，长在脑袋后面
    top_spikes = (
        _polygon(((10.8, 10.5), (9.5, 3.7), (14.7, 7.8)))
        | _mirror(_polygon(((10.8, 10.5), (9.5, 3.7), (14.7, 7.8))))
        | _polygon(((13.8, 8.5), (16.0, 1.5), (18.2, 8.5)))
    )
    a.part(top_spikes, spike_role, "ink")

    # 大脑袋
    a.part(_ellipse(16.0, 14.9, 9.7, 7.9), "body", "ink")
    # 浅色的口鼻
    muzzle = _ellipse(16.0, 19.1, 4.2, 2.9) & _ellipse(16.0, 14.9, 9.7, 7.9)
    a.paint_mask(muzzle, "light" if pattern != 1 else "highlight")
    # 鼻孔
    if pattern == 2:
        _px(a, 14, 19, "ink")
        _px(a, 17, 19, "ink")
    # 额头的小斑点
    if pattern == 1:
        _px(a, 12, 10, "shade")
        _px(a, 13, 10, "shade")
    cheeks = _rect(8, 18, 9, 18) | _mirror(_rect(8, 18, 9, 18))
    a.paint_mask(cheeks, "blush")
    _draw_eye_pair(a, expression)
    _draw_smile(a, 15, 20, "ink")

    if accessory == "scarf":
        _draw_scarf(a, 20, 6)
    elif accessory == "bow":
        _draw_bow(a, 23, 8)
    elif accessory == "flower":
        _draw_flower(a, 23, 9)
    elif accessory == "star":
        _draw_star(a, 22, 8)
    elif accessory == "leaf":
        _draw_sprout(a, 16, 8)


_BUILDERS = {
    "cat": _build_cat,
    "fox": _build_fox,
    "robot": _build_robot,
    "wizard": _build_wizard,
    "mushroom": _build_mushroom,
    "dino": _build_dino,
}


@dataclass
class GeneratedCharacter:
    name: str
    species: str
    species_name: str
    tagline: str
    palette: str
    palette_name: str
    seed: int
    frame: PixelFrame
    traits: tuple[str, ...]
    accessory: str
    expression: str

    def summary(self) -> str:
        return f"{self.name} · {self.species_name} · {self.palette_name} · 种子 {self.seed:06d}"


def _seed_for(seed: int, species_id: str) -> int:
    """把种子和物种混合成一个独立的随机数种子，保证完全可复现。"""
    species_index = next((i for i, item in enumerate(SPECIES) if item.id == species_id), 0)
    return ((int(seed) + 1) * 2654435761 + species_index * 97531 + 0x9E3779B9) & 0xFFFFFFFF


def _mix_name(seed: int, species_id: str) -> str:
    rng = random.Random(_seed_for(seed, species_id) ^ 0x5F3759DF)
    return rng.choice(NAME_PREFIXES) + rng.choice(NAME_SUFFIXES)


def _resize_nearest(frame: PixelFrame, size: int) -> PixelFrame:
    if size == frame.width == frame.height:
        return frame.copy()
    if size not in {16, 32, 64}:
        raise ValueError("支持的画布尺寸是 16、32 或 64")
    cells: list[str | None] = []
    for y in range(size):
        sy = min(frame.height - 1, int((y + 0.5) * frame.height / size))
        for x in range(size):
            sx = min(frame.width - 1, int((x + 0.5) * frame.width / size))
            cells.append(frame.get(sx, sy))
    return PixelFrame(size, size, cells)


def generate_one(species_id: str, palette_id: str, seed: int, size: int = DEFAULT_SIZE) -> GeneratedCharacter:
    """生成一个角色。相同参数总是产生相同结果。"""
    if species_id not in SPECIES_BY_ID:
        raise ValueError(f"未知的角色类型：{species_id!r}")
    if size not in {16, 32, 64}:
        raise ValueError("画布尺寸只能是 16、32 或 64")
    seed = int(seed) % 1_000_000
    species = SPECIES_BY_ID[species_id]
    palette = get_palette(palette_id)
    rng = random.Random(_seed_for(seed, species_id))

    accessory = ACCESSORIES[seed % len(ACCESSORIES)]
    expression = rng.choice(EXPRESSIONS)
    pattern = rng.randrange(3)
    art = _Art()
    _BUILDERS[species_id](art, rng, accessory, expression, pattern)
    base_frame = art.to_frame(palette)
    frame = _resize_nearest(base_frame, size)

    name = _mix_name(seed, species_id)
    traits = tuple(rng.sample(species.traits, 2))
    return GeneratedCharacter(
        name=name,
        species=species.id,
        species_name=species.name,
        tagline=species.tagline,
        palette=palette.id,
        palette_name=palette.name,
        seed=seed,
        frame=frame,
        traits=traits,
        accessory=accessory,
        expression=expression,
    )


def generate_candidates(
    species_id: str,
    palette_id: str,
    base_seed: int,
    *,
    size: int = DEFAULT_SIZE,
    count: int = 6,
) -> list[GeneratedCharacter]:
    """按基础种子生成一批各不相同的候选角色；同一组参数可重现同一批结果。"""
    if count < 1 or count > 12:
        raise ValueError("一次生成 1 到 12 个候选角色")
    base = int(base_seed) % 1_000_000
    chosen: list[GeneratedCharacter] = []
    used_names: set[str] = set()
    offset = 0
    attempts = 0
    # 相邻种子隔 5，保证六个候选的配饰按六种循环各出现一次。
    while len(chosen) < count and attempts < count * 20:
        seed = (base + offset) % 1_000_000
        char = generate_one(species_id, palette_id, seed, size)
        if char.name not in used_names:
            chosen.append(char)
            used_names.add(char.name)
        offset += 5
        attempts += 1
    return chosen


def character_to_document(char: GeneratedCharacter):
    """把生成结果封装成可编辑的 PixelDocument。"""
    from .models import PixelDocument

    return PixelDocument(
        name=char.name,
        species=char.species,
        seed=char.seed,
        palette=char.palette,
        width=char.frame.width,
        height=char.frame.height,
        frames=[char.frame.copy()],
    )


__all__ = [
    "ACCESSORIES",
    "ACCESSORY_LABELS",
    "CANVAS_SIZES",
    "DEFAULT_SIZE",
    "EXPRESSIONS",
    "GeneratedCharacter",
    "SPECIES",
    "SPECIES_BY_ID",
    "Species",
    "character_to_document",
    "generate_candidates",
    "generate_one",
]
