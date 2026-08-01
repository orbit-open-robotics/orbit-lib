"""RGB565 color constants shared across ORBIT display drivers.

Usage:
    from orbit.colors import *
    display.fill(RED)
    display.fill_rect(10, 10, 20, 20, BLUE)
"""

BLACK     = 0x0000
WHITE     = 0xFFFF
RED       = 0xF800
GREEN     = 0x07E0
BLUE      = 0x001F
YELLOW    = 0xFFE0
CYAN      = 0x07FF
MAGENTA   = 0xF81F
ORANGE    = 0xFC00
PURPLE    = 0x780F
GRAY      = 0x8410
NAVY      = 0x000F
MAROON    = 0x7800
OLIVE     = 0x7BE0
DARKGREEN = 0x03E0
DARKBLUE  = 0x0007
PINK      = 0xFC1F
BROWN     = 0x9A60