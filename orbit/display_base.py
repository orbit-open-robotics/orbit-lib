from framebuf import FrameBuffer

class DisplayBase(FrameBuffer):
    """Shared logic: show(), generic block-based blit contract.

    Note: construction is NOT shared here. ST7735Display and ILI9341Display
    each have genuinely different constructor signatures (pin modes, extra
    chip-specific kwargs), so each subclass implements its own __init__ and
    calls super(DisplayBase, self).__init__(...) to reach FrameBuffer.__init__
    directly, skipping this class deliberately.

    Color constants live in orbit.colors, not here -- colors aren't really
    display behavior, just shared data, so they don't belong on this hierarchy.

    Note on annotations: these are for editor/IDE support (autocomplete, type
    checking in VS Code/Pylance, etc.) only. MicroPython ignores them entirely
    at runtime -- they cost nothing on-device and require no `typing` import.
    """

    width: int
    height: int
    buf: bytearray

    # Lazily-allocated scratch buffer reused across blit_region() calls so
    # sprite-sized partial updates don't allocate on every frame. Sized to
    # the largest region requested so far; class-level default lets
    # subclasses skip touching it in their own __init__.
    _scratch: bytearray = None

    def write_cmd(self, cmd: int, *args: int) -> None:
        raise NotImplementedError("This feature is not implemented yet.")
        # shared low-level SPI command write (or override in subclass)

    def write_data(self, data: bytes) -> None:
        raise NotImplementedError("This feature is not implemented yet.")
        # shared low-level SPI data write (or override in subclass)

    def block(self, x0: int, y0: int, x1: int, y1: int, data: bytes) -> None:
        raise NotImplementedError("This feature is not implemented yet.")
        # shared — same command structure on both chips (SET_COLUMN/SET_PAGE/WRITE_RAM)

    def show(self) -> None:
        self.block(0, 0, self.width - 1, self.height - 1, self.buf)

    def blit_region(self, x: int, y: int, w: int, h: int) -> None:
        """Push only a sub-rectangle of the framebuffer to the display.

        This is the dirty-rectangle path: for small, fast-moving sprites
        (a game ball, a paddle) it avoids pushing the full frame — which at
        320x240x2 bytes is ~150KB over SPI — down to just the changed
        region. self.buf is a flat, row-major RGB565 buffer the full width
        of the display, so a sub-rect is not contiguous in memory; this
        copies it row-by-row into a reusable scratch buffer before handing
        it to block(), which each subclass implements with the correct
        SET_COLUMN/SET_PAGE/WRITE_RAM sequence for its chip.
        """
        # Clip to the display instead of raising: a moving sprite can
        # legitimately overshoot the edge by a sub-pixel amount for one
        # frame before its velocity flips (see Pong's wall bounce). That's
        # a normal transient, not a bug, so it should draw what's on-screen
        # and drop the rest rather than crash the game loop.
        if x < 0:
            w += x
            x = 0
        if y < 0:
            h += y
            y = 0
        if x + w > self.width:
            w = self.width - x
        if y + h > self.height:
            h = self.height - y

        if w <= 0 or h <= 0:
            return

        stride = self.width * 2  # bytes per full row, RGB565 = 2 bytes/px
        row_bytes = w * 2
        needed = row_bytes * h

        if self._scratch is None or len(self._scratch) < needed:
            self._scratch = bytearray(needed)

        src = memoryview(self.buf)
        dst = memoryview(self._scratch)
        for row in range(h):
            src_off = (y + row) * stride + x * 2
            dst_off = row * row_bytes
            dst[dst_off:dst_off + row_bytes] = src[src_off:src_off + row_bytes]

        self.block(x, y, x + w - 1, y + h - 1, dst[:needed])

    @staticmethod
    def union_rect(x0: int, y0: int, w0: int, h0: int,
                    x1: int, y1: int, w1: int, h1: int):
        """Bounding box covering two rects, e.g. a sprite's old and new
        position in one frame. Lets a moving sprite be erased and redrawn
        with a single blit_region() call instead of two, which matters
        because each blit_region() is its own SPI command sequence — fewer,
        slightly larger transfers beat more, smaller ones.
        """
        x = min(x0, x1)
        y = min(y0, y1)
        right = max(x0 + w0, x1 + w1)
        bottom = max(y0 + h0, y1 + h1)
        return x, y, right - x, bottom - y

    def _hard_reset(self) -> None:
        raise NotImplementedError("This feature is not implemented yet.")
        # shared reset pin toggling

    def _init_sequence(self) -> None:
        raise NotImplementedError  # each chip must supply its own command list