"""Authentic 84x48 1-bit Nokia 3310 LCD framebuffer and bitmap fonts.

Pure Python / MicroPython compatible (no CPython-only imports).
"""

WIDTH = 84
HEIGHT = 48

# 3x5 compact pixel font for status bar, clock, menu index numbers, and Snake score.
# Each glyph is 5 rows of 3-bit integers (bit 2 = leftmost pixel).
FONT_3X5 = {
    "0": (0b111, 0b101, 0b101, 0b101, 0b111),
    "1": (0b010, 0b110, 0b010, 0b010, 0b111),
    "2": (0b111, 0b001, 0b111, 0b100, 0b111),
    "3": (0b111, 0b001, 0b111, 0b001, 0b111),
    "4": (0b101, 0b101, 0b111, 0b001, 0b001),
    "5": (0b111, 0b100, 0b111, 0b001, 0b111),
    "6": (0b111, 0b100, 0b111, 0b101, 0b111),
    "7": (0b111, 0b001, 0b010, 0b010, 0b010),
    "8": (0b111, 0b101, 0b111, 0b101, 0b111),
    "9": (0b111, 0b101, 0b111, 0b001, 0b111),
    ":": (0b000, 0b010, 0b000, 0b010, 0b000),
    "-": (0b000, 0b000, 0b111, 0b000, 0b000),
    "/": (0b001, 0b001, 0b010, 0b100, 0b100),
    ".": (0b000, 0b000, 0b000, 0b000, 0b010),
    " ": (0b000, 0b000, 0b000, 0b000, 0b000),
    "A": (0b010, 0b101, 0b111, 0b101, 0b101),
    "B": (0b110, 0b101, 0b110, 0b101, 0b110),
    "C": (0b111, 0b100, 0b100, 0b100, 0b111),
    "D": (0b110, 0b101, 0b101, 0b101, 0b110),
    "E": (0b111, 0b100, 0b110, 0b100, 0b111),
    "F": (0b111, 0b100, 0b110, 0b100, 0b100),
    "G": (0b111, 0b100, 0b101, 0b101, 0b111),
    "H": (0b101, 0b101, 0b111, 0b101, 0b101),
    "I": (0b111, 0b010, 0b010, 0b010, 0b111),
    "J": (0b001, 0b001, 0b001, 0b101, 0b111),
    "K": (0b101, 0b101, 0b110, 0b101, 0b101),
    "L": (0b100, 0b100, 0b100, 0b100, 0b111),
    "M": (0b101, 0b111, 0b111, 0b101, 0b101),
    "N": (0b111, 0b101, 0b101, 0b101, 0b101),
    "O": (0b111, 0b101, 0b101, 0b101, 0b111),
    "P": (0b111, 0b101, 0b111, 0b100, 0b100),
    "Q": (0b111, 0b101, 0b101, 0b111, 0b001),
    "R": (0b110, 0b101, 0b110, 0b101, 0b101),
    "S": (0b111, 0b100, 0b111, 0b001, 0b111),
    "T": (0b111, 0b010, 0b010, 0b010, 0b010),
    "U": (0b101, 0b101, 0b101, 0b101, 0b111),
    "V": (0b101, 0b101, 0b101, 0b101, 0b010),
    "W": (0b101, 0b101, 0b111, 0b111, 0b101),
    "X": (0b101, 0b101, 0b010, 0b101, 0b101),
    "Y": (0b101, 0b101, 0b010, 0b010, 0b010),
    "Z": (0b111, 0b001, 0b010, 0b100, 0b111),
    "a": (0b000, 0b110, 0b011, 0b101, 0b111),
    "b": (0b100, 0b110, 0b101, 0b101, 0b110),
    "c": (0b000, 0b111, 0b100, 0b100, 0b111),
    "+": (0b000, 0b010, 0b111, 0b010, 0b000),
    "*": (0b101, 0b010, 0b101, 0b000, 0b000),
    "#": (0b101, 0b111, 0b101, 0b111, 0b101),
}

# Standard crisp 5x7 Nokia-style bitmap font (5 columns, LSB=top row, 7 rows tall).
# Proportional spacing is computed from glyph bounding boxes for authentic Nokia text feel.
FONT_5X7 = {
    " ": (0x00, 0x00, 0x00),
    "!": (0x5F,),
    '"': (0x07, 0x00, 0x07),
    "#": (0x14, 0x7F, 0x14, 0x7F, 0x14),
    "$": (0x24, 0x2A, 0x7F, 0x2A, 0x12),
    "%": (0x23, 0x13, 0x08, 0x64, 0x62),
    "&": (0x36, 0x49, 0x55, 0x22, 0x50),
    "'": (0x07,),
    "(": (0x1C, 0x22, 0x41),
    ")": (0x41, 0x22, 0x1C),
    "*": (0x14, 0x08, 0x3E, 0x08, 0x14),
    "+": (0x08, 0x08, 0x3E, 0x08, 0x08),
    ",": (0x50, 0x30),
    "-": (0x08, 0x08, 0x08, 0x08),
    ".": (0x60, 0x60),
    "/": (0x20, 0x10, 0x08, 0x04, 0x02),
    "0": (0x3E, 0x51, 0x49, 0x45, 0x3E),
    "1": (0x42, 0x7F, 0x40),
    "2": (0x42, 0x61, 0x51, 0x49, 0x46),
    "3": (0x21, 0x41, 0x45, 0x4B, 0x31),
    "4": (0x18, 0x14, 0x12, 0x7F, 0x10),
    "5": (0x27, 0x45, 0x45, 0x45, 0x39),
    "6": (0x3C, 0x4A, 0x49, 0x49, 0x30),
    "7": (0x01, 0x71, 0x09, 0x05, 0x03),
    "8": (0x36, 0x49, 0x49, 0x49, 0x36),
    "9": (0x06, 0x49, 0x49, 0x29, 0x1E),
    ":": (0x36, 0x36),
    ";": (0x56, 0x36),
    "<": (0x08, 0x14, 0x22, 0x41),
    "=": (0x14, 0x14, 0x14, 0x14),
    ">": (0x41, 0x22, 0x14, 0x08),
    "?": (0x02, 0x01, 0x51, 0x09, 0x06),
    "@": (0x32, 0x49, 0x79, 0x41, 0x3E),
    "A": (0x7E, 0x11, 0x11, 0x11, 0x7E),
    "B": (0x7F, 0x49, 0x49, 0x49, 0x36),
    "C": (0x3E, 0x41, 0x41, 0x41, 0x22),
    "D": (0x7F, 0x41, 0x41, 0x22, 0x1C),
    "E": (0x7F, 0x49, 0x49, 0x49, 0x41),
    "F": (0x7F, 0x09, 0x09, 0x09, 0x01),
    "G": (0x3E, 0x41, 0x49, 0x49, 0x7A),
    "H": (0x7F, 0x08, 0x08, 0x08, 0x7F),
    "I": (0x41, 0x7F, 0x41),
    "J": (0x20, 0x40, 0x41, 0x3F, 0x01),
    "K": (0x7F, 0x08, 0x14, 0x22, 0x41),
    "L": (0x7F, 0x40, 0x40, 0x40, 0x40),
    "M": (0x7F, 0x02, 0x0C, 0x02, 0x7F),
    "N": (0x7F, 0x04, 0x08, 0x10, 0x7F),
    "O": (0x3E, 0x41, 0x41, 0x41, 0x3E),
    "P": (0x7F, 0x09, 0x09, 0x09, 0x06),
    "Q": (0x3E, 0x41, 0x51, 0x21, 0x5E),
    "R": (0x7F, 0x09, 0x19, 0x29, 0x46),
    "S": (0x46, 0x49, 0x49, 0x49, 0x31),
    "T": (0x01, 0x01, 0x7F, 0x01, 0x01),
    "U": (0x3F, 0x40, 0x40, 0x40, 0x3F),
    "V": (0x1F, 0x20, 0x40, 0x20, 0x1F),
    "W": (0x3F, 0x40, 0x38, 0x40, 0x3F),
    "X": (0x63, 0x14, 0x08, 0x14, 0x63),
    "Y": (0x07, 0x08, 0x70, 0x08, 0x07),
    "Z": (0x61, 0x51, 0x49, 0x45, 0x43),
    "[": (0x7F, 0x41, 0x41),
    "\\": (0x02, 0x04, 0x08, 0x10, 0x20),
    "]": (0x41, 0x41, 0x7F),
    "^": (0x04, 0x02, 0x01, 0x02, 0x04),
    "_": (0x40, 0x40, 0x40, 0x40),
    "a": (0x20, 0x54, 0x54, 0x54, 0x78),
    "b": (0x7F, 0x48, 0x44, 0x44, 0x38),
    "c": (0x38, 0x44, 0x44, 0x44, 0x20),
    "d": (0x38, 0x44, 0x44, 0x48, 0x7F),
    "e": (0x38, 0x54, 0x54, 0x54, 0x18),
    "f": (0x08, 0x7E, 0x09, 0x01, 0x02),
    "g": (0x0C, 0x52, 0x52, 0x52, 0x3E),
    "h": (0x7F, 0x08, 0x04, 0x04, 0x78),
    "i": (0x44, 0x7D, 0x40),
    "j": (0x20, 0x40, 0x44, 0x3D),
    "k": (0x7F, 0x10, 0x28, 0x44),
    "l": (0x41, 0x7F, 0x40),
    "m": (0x7C, 0x04, 0x18, 0x04, 0x78),
    "n": (0x7C, 0x08, 0x04, 0x04, 0x78),
    "o": (0x38, 0x44, 0x44, 0x44, 0x38),
    "p": (0x7C, 0x14, 0x14, 0x14, 0x08),
    "q": (0x08, 0x14, 0x14, 0x18, 0x7C),
    "r": (0x7C, 0x08, 0x04, 0x04, 0x08),
    "s": (0x48, 0x54, 0x54, 0x54, 0x20),
    "t": (0x04, 0x3F, 0x44, 0x40),
    "u": (0x3C, 0x40, 0x40, 0x20, 0x7C),
    "v": (0x1C, 0x20, 0x40, 0x20, 0x1C),
    "w": (0x3C, 0x40, 0x30, 0x40, 0x3C),
    "x": (0x44, 0x28, 0x10, 0x28, 0x44),
    "y": (0x0C, 0x50, 0x50, 0x50, 0x3C),
    "z": (0x44, 0x64, 0x54, 0x4C, 0x44),
}

# Chunky 7x11 Nokia 3310 dialer / big clock digits (rows of 7-bit strings).
FONT_BIG = {
    "0": (
        " ##### ",
        "##   ##",
        "##   ##",
        "##   ##",
        "##   ##",
        "##   ##",
        "##   ##",
        "##   ##",
        "##   ##",
        "##   ##",
        " ##### ",
    ),
    "1": (
        "   ##  ",
        "  ###  ",
        " ####  ",
        "   ##  ",
        "   ##  ",
        "   ##  ",
        "   ##  ",
        "   ##  ",
        "   ##  ",
        "   ##  ",
        " ##### ",
    ),
    "2": (
        " ##### ",
        "##   ##",
        "     ##",
        "     ##",
        "    ## ",
        "   ##  ",
        "  ##   ",
        " ##    ",
        "##     ",
        "##     ",
        "#######",
    ),
    "3": (
        " ##### ",
        "##   ##",
        "     ##",
        "     ##",
        "  #### ",
        "     ##",
        "     ##",
        "     ##",
        "     ##",
        "##   ##",
        " ##### ",
    ),
    "4": (
        "    ## ",
        "   ### ",
        "  #### ",
        " ## ## ",
        "##  ## ",
        "#######",
        "    ## ",
        "    ## ",
        "    ## ",
        "    ## ",
        "    ## ",
    ),
    "5": (
        "#######",
        "##     ",
        "##     ",
        "###### ",
        "     ##",
        "     ##",
        "     ##",
        "     ##",
        "     ##",
        "##   ##",
        " ##### ",
    ),
    "6": (
        " ##### ",
        "##   ##",
        "##     ",
        "##     ",
        "###### ",
        "##   ##",
        "##   ##",
        "##   ##",
        "##   ##",
        "##   ##",
        " ##### ",
    ),
    "7": (
        "#######",
        "     ##",
        "    ## ",
        "    ## ",
        "   ##  ",
        "   ##  ",
        "  ##   ",
        "  ##   ",
        "  ##   ",
        "  ##   ",
        "  ##   ",
    ),
    "8": (
        " ##### ",
        "##   ##",
        "##   ##",
        "##   ##",
        " ##### ",
        "##   ##",
        "##   ##",
        "##   ##",
        "##   ##",
        "##   ##",
        " ##### ",
    ),
    "9": (
        " ##### ",
        "##   ##",
        "##   ##",
        "##   ##",
        "##   ##",
        " ######",
        "     ##",
        "     ##",
        "     ##",
        "##   ##",
        " ##### ",
    ),
    "*": (
        "       ",
        "       ",
        "   #   ",
        " # # # ",
        "  ###  ",
        "#######",
        "  ###  ",
        " # # # ",
        "   #   ",
        "       ",
        "       ",
    ),
    "#": (
        "       ",
        "  # #  ",
        "  # #  ",
        "#######",
        "  # #  ",
        "  # #  ",
        "  # #  ",
        "#######",
        "  # #  ",
        "  # #  ",
        "       ",
    ),
    ":": (
        "   ",
        "   ",
        "## ",
        "## ",
        "   ",
        "   ",
        "   ",
        "## ",
        "## ",
        "   ",
        "   ",
    ),
    "+": (
        "       ",
        "       ",
        "   #   ",
        "   #   ",
        "   #   ",
        " ##### ",
        "   #   ",
        "   #   ",
        "   #   ",
        "       ",
        "       ",
    ),
    "-": (
        "       ",
        "       ",
        "       ",
        "       ",
        "       ",
        " ##### ",
        "       ",
        "       ",
        "       ",
        "       ",
        "       ",
    ),
    ".": (
        "   ",
        "   ",
        "   ",
        "   ",
        "   ",
        "   ",
        "   ",
        "   ",
        "   ",
        "## ",
        "## ",
    ),
    " ": (
        "    ",
        "    ",
        "    ",
        "    ",
        "    ",
        "    ",
        "    ",
        "    ",
        "    ",
        "    ",
        "    ",
    ),
}


class FrameBuffer:
    """84x48 monochrome LCD framebuffer (0 = LCD background, 1 = dark pixel)."""

    def __init__(self, width=WIDTH, height=HEIGHT):
        self.width = width
        self.height = height
        self.buf = bytearray(width * height)
        self.dirty = True

    def clear(self, color=0):
        c = 1 if color else 0
        buf = self.buf
        for i in range(len(buf)):
            buf[i] = c
        self.dirty = True

    def pixel(self, x, y, color=1):
        if 0 <= x < self.width and 0 <= y < self.height:
            self.buf[y * self.width + x] = 1 if color else 0
            self.dirty = True

    def get_pixel(self, x, y):
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.buf[y * self.width + x]
        return 0

    def hline(self, x, y, w, color=1):
        if y < 0 or y >= self.height or w <= 0:
            return
        x0 = 0 if x < 0 else x
        x1 = self.width if x + w > self.width else x + w
        c = 1 if color else 0
        row_off = y * self.width
        buf = self.buf
        for ix in range(x0, x1):
            buf[row_off + ix] = c
        self.dirty = True

    def vline(self, x, y, h, color=1):
        if x < 0 or x >= self.width or h <= 0:
            return
        y0 = 0 if y < 0 else y
        y1 = self.height if y + h > self.height else y + h
        c = 1 if color else 0
        w = self.width
        buf = self.buf
        for iy in range(y0, y1):
            buf[iy * w + x] = c
        self.dirty = True

    def rect(self, x, y, w, h, color=1):
        if w <= 0 or h <= 0:
            return
        self.hline(x, y, w, color)
        self.hline(x, y + h - 1, w, color)
        self.vline(x, y, h, color)
        self.vline(x + w - 1, y, h, color)

    def fill_rect(self, x, y, w, h, color=1):
        if w <= 0 or h <= 0:
            return
        x0 = 0 if x < 0 else x
        y0 = 0 if y < 0 else y
        x1 = self.width if x + w > self.width else x + w
        y1 = self.height if y + h > self.height else y + h
        c = 1 if color else 0
        stride = self.width
        buf = self.buf
        for iy in range(y0, y1):
            row_off = iy * stride
            for ix in range(x0, x1):
                buf[row_off + ix] = c
        self.dirty = True

    def invert_rect(self, x, y, w, h):
        x0 = 0 if x < 0 else x
        y0 = 0 if y < 0 else y
        x1 = self.width if x + w > self.width else x + w
        y1 = self.height if y + h > self.height else y + h
        stride = self.width
        buf = self.buf
        for iy in range(y0, y1):
            row_off = iy * stride
            for ix in range(x0, x1):
                buf[row_off + ix] ^= 1
        self.dirty = True

    def draw_sprite(self, x, y, rows, color=1):
        """Draw an ASCII bitmap sprite where '#' or '1' sets a pixel."""
        for dy, row in enumerate(rows):
            py = y + dy
            if py < 0 or py >= self.height:
                continue
            for dx, ch in enumerate(row):
                if ch == "#" or ch == "1":
                    px = x + dx
                    if 0 <= px < self.width:
                        self.buf[py * self.width + px] = 1 if color else 0
        self.dirty = True

    def measure_text(self, text, bold=False):
        if not text:
            return 0
        w = 0
        for i, ch in enumerate(text):
            cols = FONT_5X7.get(ch, FONT_5X7["?"])
            w += len(cols) + (1 if bold else 0)
            if i < len(text) - 1:
                w += 1
        return w

    def text(self, text, x, y, color=1, bold=False):
        """Draw proportional 5x7 Nokia text. bold=True doubles columns like 3310 headers."""
        cx = x
        for ch in text:
            cols = FONT_5X7.get(ch, FONT_5X7["?"])
            for col_idx, col_bits in enumerate(cols):
                for row_idx in range(7):
                    if (col_bits >> row_idx) & 1:
                        self.pixel(cx + col_idx, y + row_idx, color)
                        if bold:
                            self.pixel(cx + col_idx + 1, y + row_idx, color)
            cx += len(cols) + (2 if bold else 1)
        return cx

    def text_centered(self, text, y, color=1, bold=False, x0=0, x1=None):
        if x1 is None:
            x1 = self.width
        tw = self.measure_text(text, bold=bold)
        x = x0 + (x1 - x0 - tw) // 2
        self.text(text, x, y, color=color, bold=bold)

    def text_small(self, text, x, y, color=1):
        """Draw 3x5 compact pixel font."""
        cx = x
        for ch in text:
            rows = FONT_3X5.get(ch) or FONT_3X5.get(ch.upper(), FONT_3X5[" "])
            for ry, bits in enumerate(rows):
                if bits & 4:
                    self.pixel(cx, y + ry, color)
                if bits & 2:
                    self.pixel(cx + 1, y + ry, color)
                if bits & 1:
                    self.pixel(cx + 2, y + ry, color)
            cx += 4
        return cx

    def text_small_centered(self, text, y, color=1):
        tw = self.measure_small(text)
        self.text_small(text, (self.width - tw) // 2, y, color=color)

    def measure_small(self, text):
        if not text:
            return 0
        return len(text) * 4 - 1

    def text_small_right(self, text, right_x, y, color=1):
        tw = self.measure_small(text)
        self.text_small(text, right_x - tw, y, color=color)

    def measure_big(self, text):
        if not text:
            return 0
        w = 0
        for i, ch in enumerate(text):
            rows = FONT_BIG.get(ch, FONT_BIG[" "])
            w += len(rows[0])
            if i < len(text) - 1:
                w += 1
        return w

    def text_big(self, text, x, y, color=1):
        """Draw chunky 7x11 Nokia dialer / clock digits."""
        cx = x
        for ch in text:
            rows = FONT_BIG.get(ch, FONT_BIG[" "])
            self.draw_sprite(cx, y, rows, color=color)
            cx += len(rows[0]) + 1
        return cx

    def text_big_right(self, text, right_x, y, color=1):
        tw = self.measure_big(text)
        self.text_big(text, right_x - tw, y, color=color)

    def text_big_centered(self, text, y, color=1):
        tw = self.measure_big(text)
        self.text_big(text, (self.width - tw) // 2, y, color=color)

    def iter_h_runs(self):
        """Yield (x, y, run_width) for all horizontal runs of dark pixels.

        Dramatically speeds up scaled rendering on Tufty 2350 by batching
        contiguous pixels in each scanline into a single rectangle draw.
        """
        buf = self.buf
        w = self.width
        h = self.height
        for y in range(h):
            row_off = y * w
            x = 0
            while x < w:
                if buf[row_off + x]:
                    start = x
                    x += 1
                    while x < w and buf[row_off + x]:
                        x += 1
                    yield start, y, x - start
                else:
                    x += 1
