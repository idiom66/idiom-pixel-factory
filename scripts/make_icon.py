"""重新生成应用图标（PNG + ICO）。运行：python scripts/make_icon.py"""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PIL import Image, ImageDraw  # noqa: E402

from idiom_pixel_factory.core.generator import generate_one  # noqa: E402
from idiom_pixel_factory.core.imaging import frame_to_image  # noqa: E402


def make_icon() -> Path:
    assets = ROOT / "src" / "idiom_pixel_factory" / "assets"
    assets.mkdir(parents=True, exist_ok=True)

    size = 256
    # 圆角深色底板，带一点从上到下的颜色变化。
    gradient = Image.new("RGB", (1, size))
    top = (16, 36, 57)
    bottom = (22, 55, 69)
    pixels = gradient.load()
    for y in range(size):
        t = y / (size - 1)
        pixels[0, y] = tuple(round(a + (b - a) * t) for a, b in zip(top, bottom))
    background = gradient.resize((size, size)).convert("RGBA")
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((4, 4, size - 5, size - 5), radius=54, fill=255)
    icon = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    icon.paste(background, (0, 0), mask)
    draw = ImageDraw.Draw(icon)
    draw.rounded_rectangle((5, 5, size - 6, size - 6), radius=54, outline=(74, 108, 138, 255), width=3)

    # 小星点背景
    for x, y, r, color in ((57, 63, 4, (255, 211, 130, 230)), (207, 61, 3, (123, 224, 195, 220)), (197, 206, 3, (255, 198, 92, 200)), (48, 195, 2, (143, 170, 195, 190))):
        draw.rectangle((x - r, y - r, x + r, y + r), fill=color)

    # 主角：一只薄荷汽水小猫
    character = generate_one("cat", "mint", 48213, 32)
    sprite = frame_to_image(character.frame, scale=6)
    shadow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse((72, 204, 184, 228), fill=(5, 16, 25, 120))
    icon = Image.alpha_composite(icon, shadow)
    icon.alpha_composite(sprite, ((size - sprite.width) // 2, 32))

    png_path = assets / "app_icon.png"
    icon.save(png_path, format="PNG", optimize=True)
    icon.save(assets / "app_icon.ico", format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(f"icon saved: {png_path}")
    return png_path


if __name__ == "__main__":
    make_icon()
