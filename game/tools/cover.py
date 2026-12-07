"""Compose the title lettering and menu on the native pixel grid."""
from PIL import Image, ImageDraw

TITLE_SHADOW, TITLE_RULE, TITLE_FACE = 1, 2, 3
MENU_PALETTE = 7
MENU_INK = 4 * MENU_PALETTE
MENU_RED = MENU_INK + 2
MENU_CREAM = MENU_INK + 3

# The large serifs have a 17-pixel cap height. Counters are cut from the mask.
TITLE_SERIFS = {
    "L": (15, [(0, 0), (8, 0), (8, 1), (6, 2), (6, 14), (10, 14), (12, 13),
               (13, 11), (14, 11), (14, 16), (0, 16), (0, 15), (2, 14), (2, 2), (0, 1)], []),
    "A": (17, [(6, 0), (10, 0), (15, 14), (16, 15), (16, 16), (9, 16), (9, 15),
               (11, 14), (10, 12), (4, 12), (3, 14), (5, 15), (5, 16), (0, 16),
               (0, 15), (1, 14)], [(7, 4), (5, 10), (9, 10)]),
    "S": (15, [(4, 0), (13, 0), (14, 1), (14, 5), (13, 5), (12, 3), (10, 2),
               (6, 2), (4, 3), (4, 5), (6, 6), (11, 8), (13, 9), (14, 11),
               (14, 13), (12, 15), (10, 16), (3, 16), (0, 15), (0, 11), (1, 11),
               (2, 13), (4, 14), (9, 14), (10, 13), (10, 12), (9, 11), (4, 9),
               (2, 8), (0, 6), (0, 4), (1, 2)], []),
    "T": (16, [(0, 0), (15, 0), (15, 5), (14, 5), (12, 2), (9, 2), (9, 14),
               (12, 15), (12, 16), (3, 16), (3, 15), (5, 14), (5, 2), (2, 2), (0, 5)], []),
    "R": (17, [(0, 0), (10, 0), (13, 1), (15, 3), (15, 6), (13, 8), (10, 9),
               (14, 14), (16, 15), (16, 16), (11, 16), (6, 9), (6, 14), (8, 15),
               (8, 16), (0, 16), (0, 15), (2, 14), (2, 2), (0, 1)],
          [(6, 2), (9, 2), (11, 3), (11, 5), (10, 6), (9, 7), (6, 7)]),
    "U": (17, [(0, 0), (8, 0), (8, 1), (6, 2), (6, 12), (7, 13), (9, 14), (11, 14),
               (13, 12), (13, 2), (11, 1), (11, 0), (16, 0), (16, 1), (15, 2),
               (15, 12), (14, 14), (11, 16), (6, 16), (3, 14), (2, 12), (2, 2), (0, 1)], []),
    "N": (17, [(0, 0), (6, 0), (13, 10), (13, 2), (11, 1), (11, 0), (16, 0),
               (16, 1), (15, 2), (15, 16), (12, 16), (4, 5), (4, 14), (6, 15),
               (6, 16), (0, 16), (0, 15), (2, 14), (2, 2), (0, 1)], []),
}

SMALL_SERIFS = {
    "E": "1111111 0110011 0110001 0110100 0111100 0110100 0110001 0110011 1111111",
    "D": "1111100 0110110 0110011 0110011 0110011 0110011 0110011 0110110 1111100",
    "I": "1111 0110 0110 0110 0110 0110 0110 0110 1111",
    "'": "11 11 01 10 00 00 00 00 00",
    "S": "0111111 1100011 1100001 1110000 0111110 0000111 1000011 1100011 1111110",
}


def draw_glyph(draw, x, y, rows, color):
    for row, pixels in enumerate(rows):
        for col, pixel in enumerate(pixels):
            if pixel == "1":
                draw.point((x + col, y + row), fill=color)


def title_lettering(image):
    small = [SMALL_SERIFS[letter].split() for letter in "EDDIE'S"]
    small_width = sum(len(rows[0]) for rows in small) + len(small) - 1
    small_left = (image.width - small_width) // 2
    small_mask = Image.new("1", (small_width, 9))
    small_draw = ImageDraw.Draw(small_mask)
    x = 0
    for rows in small:
        draw_glyph(small_draw, x, 0, rows, 1)
        x += len(rows[0]) + 1

    # Two pixels of tracking between letters, with a wider space between words.
    words = ("LAST", "RUN")
    large_width = sum(sum(TITLE_SERIFS[c][0] for c in word) + 2 * (len(word) - 1)
                      for word in words) + 6
    large_mask = Image.new("1", (large_width, 17))
    large_draw = ImageDraw.Draw(large_mask)
    x = 0
    for word in words:
        for letter in word:
            width, silhouette, counter = TITLE_SERIFS[letter]
            large_draw.polygon([(x + dx, dy) for dx, dy in silhouette], fill=1)
            if counter:
                large_draw.polygon([(x + dx, dy) for dx, dy in counter], fill=0)
            x += width + 2
        x += 4

    for mask, left, top in ((small_mask, small_left, 3),
                            (large_mask, (image.width - large_width) // 2, 14)):
        image.paste(TITLE_SHADOW, (left + 1, top + 1), mask)
        image.paste(TITLE_FACE, (left, top), mask)

    draw = ImageDraw.Draw(image)
    draw.line((20, 8, small_left - 5, 8), fill=TITLE_RULE)
    draw.line((image.width - small_left + 4, 8, 139, 8), fill=TITLE_RULE)


def draw_word(draw, x, y, word, glyphs, spacing=6):
    for letter in word:
        draw_glyph(draw, x, y, glyphs[letter].split(), MENU_CREAM)
        x += spacing


def keycap(draw, x, letter, glyphs):
    draw.polygon(
        [(x + 2, 122), (x + 10, 122), (x + 12, 124), (x + 12, 130),
         (x + 10, 132), (x + 2, 132), (x, 130), (x, 124)],
        outline=MENU_CREAM,
    )
    draw_word(draw, x + 4, 124, letter, glyphs)


def illustration(scene_path, glyphs):
    with Image.open(scene_path) as scene:
        if scene.mode != "P" or scene.size != (160, 120):
            raise ValueError("Title art must be a 160 by 120 indexed PNG")

        palette = scene.getpalette()[:96]
        image = Image.new("P", (160, 144), MENU_INK)
        image.putpalette(scene.getpalette())
        image.paste(scene, (0, 0))

    title_lettering(image)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 120, 159, 143), fill=MENU_INK)
    draw.line((0, 120, 159, 120), fill=MENU_RED)
    keycap(draw, 10, "A", glyphs)
    draw_word(draw, 27, 124, "START RUN", glyphs)
    keycap(draw, 96, "B", glyphs)
    draw_word(draw, 113, 124, "GUIDE", glyphs)
    draw_word(draw, 33, 136, "BEST", glyphs)

    inks = ["#{:02x}{:02x}{:02x}".format(*palette[i:i + 3]) for i in range(0, 96, 3)]
    return image, [inks[i:i + 4] for i in range(0, 32, 4)]


def score_digits(glyphs):
    for digit in "0123456789":
        tile = Image.new("P", (8, 8), MENU_INK)
        draw_word(ImageDraw.Draw(tile), 1, 0, digit, glyphs)
        yield tile.point(lambda index: index % 4)
