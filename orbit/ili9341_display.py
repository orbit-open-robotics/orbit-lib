import sys
import framebuf
from time import sleep
from machine import Pin, SPI
from micropython import const
from orbit.display_base import DisplayBase


class ILI9341Display(DisplayBase):
    """ILI9341 driver, MicroPython-only, framebuffer-based.
    Note: Use a Pico 2 for this due to storage requirements"""

    # Command constants from ILI9341 datasheet
    SWRESET = const(0x01)
    SLPOUT = const(0x11)
    NORON = const(0x13)
    INVOFF = const(0x20)
    INVON = const(0x21)
    GAMMASET = const(0x26)
    DISPLAY_OFF = const(0x28)
    DISPLAY_ON = const(0x29)
    SET_COLUMN = const(0x2A)
    SET_PAGE = const(0x2B)
    WRITE_RAM = const(0x2C)
    MADCTL = const(0x36)
    VSCRSADD = const(0x37)
    PIXFMT = const(0x3A)
    FRMCTR1 = const(0xB1)
    DFUNCTR = const(0xB6)
    PWCTR1 = const(0xC0)
    PWCTR2 = const(0xC1)
    PWCTRA = const(0xCB)
    PWCTRB = const(0xCF)
    VMCTR1 = const(0xC5)
    VMCTR2 = const(0xC7)
    GMCTRP1 = const(0xE0)
    GMCTRN1 = const(0xE1)
    DTCA = const(0xE8)
    DTCB = const(0xEA)
    POSC = const(0xED)
    ENABLE3G = const(0xF2)
    PUMPRC = const(0xF7)

    MIRROR_ROTATE = {
        (False, 0): 0x80, (False, 90): 0xE0,
        (False, 180): 0x40, (False, 270): 0x20,
        (True, 0): 0xC0, (True, 90): 0x60,
        (True, 180): 0x00, (True, 270): 0xA0
    }

    def __init__(
        self,
        spi_num: int = 0,
        sck: int = 18,
        mosi: int = 19,
        cs: int = 8,
        dc: int = 6,
        rst: int = 7,
        width: int = 240,
        height: int = 320,
        rotation: int = 0,
        mirror: bool = False,
        bgr: bool = True,
        gamma: bool = True,
        x_offset: int = 0,
        y_offset: int = 0
        ) -> None:
        # cs, dc, rst are pin NUMBERS — this class constructs the Pin objects
        self.spi = SPI(spi_num, baudrate=40_000_000, polarity=0, phase=0, sck=sck, mosi=mosi)
        
        self.cs = Pin(cs, Pin.OUT, value=1)
        self.dc = Pin(dc, Pin.OUT, value=0)
        self.rst = Pin(rst, Pin.OUT, value=1)
        self.width: int = width
        self.height: int = height

        if (mirror, rotation) not in self.MIRROR_ROTATE:
            raise ValueError('Rotation must be 0, 90, 180 or 270.')
        self.rotation: int = self.MIRROR_ROTATE[mirror, rotation]
        if bgr:
            self.rotation |= 0b00001000

        self.offset: bool = bool(x_offset or y_offset)
        self.x_offset: int = x_offset
        self.y_offset: int = y_offset

        # FrameBuffer setup
        self.buf: bytearray = bytearray(width * height * 2)  # RGB565
        super(DisplayBase, self).__init__(self.buf, width, height, framebuf.RGB565)

        self._init_sequence(gamma)
        
    def defaults(self) -> dict[str, int]:
        return {
            'spi_num': 0,
            'sck': 18,
            'mosi': 19,
            'cs': 8,
            'dc':  6,
            'rst': 7,
            'width': 240,
            'height': 320
            }

    def write_cmd(self, command: int, *args: int) -> None:
        self.dc(0)
        self.cs(0)
        self.spi.write(bytearray([command]))
        self.cs(1)
        if len(args) > 0:
            self.write_data(bytearray(args))

    def write_data(self, data: bytes) -> None:
        self.dc(1)
        self.cs(0)
        self.spi.write(data)
        self.cs(1)

    def _hard_reset(self) -> None:
        self.rst(0)
        sleep(.05)
        self.rst(1)
        sleep(.05)

    def _init_sequence(self, gamma: bool = True) -> None:
        self._hard_reset()
        self.write_cmd(self.SWRESET)
        sleep(.1)
        self.write_cmd(self.PWCTRB, 0x00, 0xC1, 0x30)
        self.write_cmd(self.POSC, 0x64, 0x03, 0x12, 0x81)
        self.write_cmd(self.DTCA, 0x85, 0x00, 0x78)
        self.write_cmd(self.PWCTRA, 0x39, 0x2C, 0x00, 0x34, 0x02)
        self.write_cmd(self.PUMPRC, 0x20)
        self.write_cmd(self.DTCB, 0x00, 0x00)
        self.write_cmd(self.PWCTR1, 0x23)
        self.write_cmd(self.PWCTR2, 0x10)
        self.write_cmd(self.VMCTR1, 0x3E, 0x28)
        self.write_cmd(self.VMCTR2, 0x86)
        self.write_cmd(self.MADCTL, self.rotation)
        self.write_cmd(self.VSCRSADD, 0x00)
        self.write_cmd(self.PIXFMT, 0x55)
        self.write_cmd(self.FRMCTR1, 0x00, 0x18)
        self.write_cmd(self.DFUNCTR, 0x08, 0x82, 0x27)
        self.write_cmd(self.ENABLE3G, 0x00)
        self.write_cmd(self.GAMMASET, 0x01)
        if gamma:
            self.write_cmd(self.GMCTRP1, 0x0F, 0x31, 0x2B, 0x0C, 0x0E, 0x08,
                           0x4E, 0xF1, 0x37, 0x07, 0x10, 0x03, 0x0E, 0x09, 0x00)
            self.write_cmd(self.GMCTRN1, 0x00, 0x0E, 0x14, 0x03, 0x11, 0x07,
                           0x31, 0xC1, 0x48, 0x08, 0x0F, 0x0C, 0x31, 0x36, 0x0F)
        self.write_cmd(self.SLPOUT)
        sleep(.1)
        self.write_cmd(self.DISPLAY_ON)
        sleep(.1)

    def block(self, x0: int, y0: int, x1: int, y1: int, data: bytes) -> None:
        if self.offset:
            x0 += self.x_offset
            x1 += self.x_offset
            y0 += self.y_offset
            y1 += self.y_offset
        self.write_cmd(self.SET_COLUMN, x0 >> 8, x0 & 0xff, x1 >> 8, x1 & 0xff)
        self.write_cmd(self.SET_PAGE, y0 >> 8, y0 & 0xff, y1 >> 8, y1 & 0xff)
        self.write_cmd(self.WRITE_RAM)
        self.write_data(data)

    def show(self) -> None:
        self.block(0, 0, self.width - 1, self.height - 1, self.buf)