"""八套纯本地配色方案。每套颜色都包含描边、主体、暗部、亮部、装饰与高光。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Palette:
    id: str
    name: str
    mood: str
    ink: str
    body: str
    shade: str
    light: str
    accent: str
    accent2: str
    blush: str
    highlight: str

    @property
    def swatches(self) -> tuple[str, ...]:
        return (
            self.ink,
            self.body,
            self.shade,
            self.light,
            self.accent,
            self.accent2,
            self.blush,
            self.highlight,
        )

    @property
    def preview_colors(self) -> tuple[str, ...]:
        return (self.body, self.accent, self.accent2, self.light)

    def color_for_role(self, role: str) -> str:
        mapping = {
            "ink": self.ink,
            "body": self.body,
            "shade": self.shade,
            "light": self.light,
            "accent": self.accent,
            "accent2": self.accent2,
            "blush": self.blush,
            "highlight": self.highlight,
        }
        return mapping[role]


PALETTES: tuple[Palette, ...] = (
    Palette(
        id="mint",
        name="薄荷汽水",
        mood="清爽、冒泡的小勇气",
        ink="#163A3C",
        body="#67D5B5",
        shade="#39A98C",
        light="#C7F7E5",
        accent="#FF9568",
        accent2="#FFD66B",
        blush="#FF9BA8",
        highlight="#FFFEF4",
    ),
    Palette(
        id="tangerine",
        name="橘子汽水",
        mood="暖洋洋的，像晒过太阳",
        ink="#3C2520",
        body="#FFAC5C",
        shade="#E27D45",
        light="#FFE2AE",
        accent="#52CDB7",
        accent2="#FFE16B",
        blush="#FF8B84",
        highlight="#FFFAEE",
    ),
    Palette(
        id="berry",
        name="莓莓奶昔",
        mood="甜甜软软，今天也可爱",
        ink="#43273E",
        body="#F59AB8",
        shade="#D7779F",
        light="#FFD9E5",
        accent="#FFD45C",
        accent2="#9CE0CB",
        blush="#FF7C9D",
        highlight="#FFF9FB",
    ),
    Palette(
        id="blueberry",
        name="星夜蓝莓",
        mood="安静的夜里，也会发光",
        ink="#1B2850",
        body="#7E9BFF",
        shade="#5471DA",
        light="#CCD9FF",
        accent="#FFE166",
        accent2="#97E7D6",
        blush="#F4A5D3",
        highlight="#F9FBFF",
    ),
    Palette(
        id="forest",
        name="森林晨露",
        mood="带着松针和青苔的呼吸",
        ink="#1E392D",
        body="#80CB8D",
        shade="#4E9F73",
        light="#D8F2BF",
        accent="#FF9A5E",
        accent2="#FFE170",
        blush="#FFAD9E",
        highlight="#FBFFF3",
    ),
    Palette(
        id="grape",
        name="葡萄软糖",
        mood="奇思妙想，软乎乎",
        ink="#2F2754",
        body="#B090F3",
        shade="#7D65D1",
        light="#E5D9FF",
        accent="#FFD05C",
        accent2="#7CDCC8",
        blush="#FFA0D0",
        highlight="#FFFAFF",
    ),
    Palette(
        id="latte",
        name="焦糖拿铁",
        mood="慢热，但越相处越暖",
        ink="#3B2A24",
        body="#CA9975",
        shade="#A06E52",
        light="#F2D9BA",
        accent="#FF7F63",
        accent2="#FFE18B",
        blush="#F4A39B",
        highlight="#FFFAF0",
    ),
    Palette(
        id="snow",
        name="月白绒绒",
        mood="干净轻盈，像一小朵云",
        ink="#263C4B",
        body="#DAE8EF",
        shade="#A5BFD0",
        light="#F9FDFF",
        accent="#FFB95E",
        accent2="#8CCDEB",
        blush="#FFB2C3",
        highlight="#FFFFFF",
    ),
)

PALETTE_BY_ID: dict[str, Palette] = {palette.id: palette for palette in PALETTES}


def get_palette(palette_id: str) -> Palette:
    """按 id 取色盘；未知 id 回退到薄荷汽水，保证旧工程可打开。"""
    return PALETTE_BY_ID.get(palette_id, PALETTES[0])


ROLE_LABELS: dict[str, str] = {
    "ink": "描边",
    "body": "主色",
    "shade": "暗部",
    "light": "亮部",
    "accent": "点缀",
    "accent2": "辅色",
    "blush": "腮红",
    "highlight": "高光",
}


__all__ = ["PALETTES", "PALETTE_BY_ID", "ROLE_LABELS", "Palette", "get_palette"]
