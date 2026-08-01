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

    def _hard_reset(self) -> None:
        raise NotImplementedError("This feature is not implemented yet.")
        # shared reset pin toggling

    def _init_sequence(self) -> None:
        raise NotImplementedError  # each chip must supply its own command list