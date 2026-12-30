from __future__ import annotations

from idiom_pixel_factory.core.generator import (
    ACCESSORIES,
    CANVAS_SIZES,
    SPECIES,
    character_to_document,
    generate_candidates,
    generate_one,
)
from idiom_pixel_factory.core.palettes import PALETTES, ROLE_LABELS


def test_palettes_are_distinct_and_complete():
    assert len(PALETTES) == 8
    assert len({p.id for p in PALETTES}) == 8
    assert len({p.name for p in PALETTES}) == 8
    assert len(ROLE_LABELS) == 8
    for palette in PALETTES:
        assert len(palette.swatches) == 8
        assert all(color.startswith("#") and len(color) == 7 for color in palette.swatches)


def test_all_species_render_colorful_nonempty_sprites():
    assert len(SPECIES) == 6
    for species in SPECIES:
        for palette in PALETTES:
            char = generate_one(species.id, palette.id, seed=48213, size=32)
            assert char.frame.width == 32 and char.frame.height == 32
            assert len(char.frame.cells) == 1024
            filled = [cell for cell in char.frame.cells if cell is not None]
            # 足够多的不透明像素，且使用多种颜色
            assert len(filled) > 280
            assert len(set(filled)) >= 4
            assert char.name and char.species == species.id and char.palette == palette.id
            assert char.seed == 48213
            assert char.tagline == species.tagline
            assert len(char.traits) == 2
            assert char.frame.cells == generate_one(species.id, palette.id, 48213, 32).frame.cells


def test_names_can_contain_chinese_and_seed_display():
    char = generate_one("cat", "mint", 48213, 32)
    assert char.name == "星尘绒球"
    assert char.accessory == "star"
    assert f"{char.seed:06d}" == "048213"


def test_different_seeds_make_different_sprites():
    a = generate_one("fox", "tangerine", 111111, 32).frame.cells
    b = generate_one("fox", "tangerine", 111112, 32).frame.cells
    c = generate_one("fox", "mint", 111111, 32).frame.cells
    assert a != b
    assert a != c


def test_sizes_are_valid_and_pixel_art_scaled():
    assert [size for size, _ in CANVAS_SIZES] == [16, 32, 64]
    for size in (16, 32, 64):
        char = generate_one("mushroom", "forest", 161803, size)
        assert char.frame.width == size and char.frame.height == size
        assert len(char.frame.cells) == size * size
        assert any(cell is not None for cell in char.frame.cells)
    small = generate_one("mushroom", "forest", 161803, 16).frame
    large = generate_one("mushroom", "forest", 161803, 64).frame
    # 64×64 是 32×32 的整数倍最近邻放大：每 2×2 同色
    mid = generate_one("mushroom", "forest", 161803, 32).frame
    for y in range(32):
        for x in range(32):
            assert large.get(2 * x, 2 * y) == mid.get(x, y)
            assert large.get(2 * x + 1, 2 * y + 1) == mid.get(x, y)
    assert small.width == 16


def test_generate_candidates_is_deterministic_and_varied():
    a = generate_candidates("cat", "mint", 48213, size=32, count=6)
    b = generate_candidates("cat", "mint", 48213, size=32, count=6)
    assert len(a) == 6
    assert [c.seed for c in a] == [c.seed for c in b]
    assert [c.frame.cells for c in a] == [c.frame.cells for c in b]
    assert len({c.name for c in a}) == 6
    assert len({tuple(c.frame.cells) for c in a}) >= 4
    assert len({c.accessory for c in a}) >= 4
    for c in a:
        assert ROLE_LABELS  # 保持对常量导入的使用，避免 lint 误报
        assert c.accessory in ACCESSORIES
    # 超界种子也与取模后的结果一致
    assert [c.frame.cells for c in generate_candidates("cat", "mint", 48213 + 1_000_000)] == [c.frame.cells for c in a]


def test_invalid_arguments_rejected():
    for kwargs in ({"species_id": "unicorn"}, {"palette_id": "mint", "size": 17}, {"count": 0}):
        try:
            if "count" in kwargs:
                generate_candidates("cat", "mint", 1, count=0)
            else:
                generate_one(**{"species_id": "cat", "palette_id": "mint", "seed": 1, **kwargs})
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {kwargs}")


def test_character_to_document():
    char = generate_one("dino", "grape", 141421, 32)
    doc = character_to_document(char)
    assert doc.name == char.name
    assert doc.species == "dino"
    assert doc.palette == "grape"
    assert doc.seed == 141421
    assert doc.width == 32 and doc.height == 32
    assert len(doc.frames) == 1
    assert doc.frames[0].cells == char.frame.cells
    assert doc.undo() is False
