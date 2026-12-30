from machine import Pin
from time import sleep_us


class Keyboard:
    """Reads the buttons and reports which piano keys are down.

    Subclasses only differ in how they read the hardware. Everything that
    uses a Keyboard just calls pressed() and gets a list of key names.
    """

    def __init__(self, keys):
        """keys: the key names in wiring order, e.g. ["C4", "D4", "E4"]."""
        self.keys = list(keys)

    def _read(self):
        """Return a list of True/False, one per key (True = pressed)."""
        raise NotImplementedError

    def pressed(self):
        """The names of the keys that are down right now."""
        states = self._read()
        return [self.keys[i] for i in range(len(self.keys)) if states[i]]


class PinKeyboard(Keyboard):
    """One GPIO pin per key. Wire each button between its pin and GND."""

    def __init__(self, keys, pins):
        super().__init__(keys)
        if len(pins) != len(self.keys):
            raise ValueError("need exactly one pin per key")
        self._pins = [Pin(p, Pin.IN, Pin.PULL_UP) for p in pins]

    def _read(self):
        return [not pin.value() for pin in self._pins]       # pressed = low


class MuxKeyboard(Keyboard):
    """Keys read through 16-channel multiplexers (such as the CD74HC4067).

    Wire each button between a mux channel (C0..C15) and GND. All the muxes
    share the same select pins, and each mux has its own signal pin
    (its SIG/common pin). Tie each mux's enable pin to GND.
    Keys are numbered mux 0 channel 0..15, then mux 1 channel 0..15, and so on.
    """

    def __init__(self, keys, select_pins, signal_pins, settle_us=10):
        super().__init__(keys)
        self._select = [Pin(p, Pin.OUT) for p in select_pins]
        self._signals = [Pin(p, Pin.IN, Pin.PULL_UP) for p in signal_pins]
        self._channels = 1 << len(self._select)
        self._settle = settle_us
        if len(self.keys) > self._channels * len(self._signals):
            raise ValueError("more keys than the muxes have channels")

    def _read(self):
        states = [False] * len(self.keys)
        for channel in range(self._channels):
            for bit, pin in enumerate(self._select):
                pin.value((channel >> bit) & 1)
            sleep_us(self._settle)                           # let the mux settle
            for m, signal in enumerate(self._signals):
                i = m * self._channels + channel
                if i < len(states):
                    states[i] = not signal.value()           # pressed = low
        return states


class ShiftRegisterKeyboard(Keyboard):
    """Keys read through a chain of 74HC165 shift registers (8 keys each).

    Wire each button between an input (A..H) and GND, with a 10k resistor
    from each input to 3.3 V. Chip 1 is the chip wired to the Pico: its Q_H
    output goes to the data pin. Key 0 is input A of chip 1, key 7 is input H,
    key 8 is input A of chip 2, and so on. Chain the chips by connecting chip
    2's Q_H to chip 1's SER input, chip 3's Q_H to chip 2's SER, and so on.
    Tie the last chip's SER to GND. All chips share the clock and latch pins.
    """

    def __init__(self, keys, data, clock, latch):
        super().__init__(keys)
        self._data = Pin(data, Pin.IN)
        self._clock = Pin(clock, Pin.OUT, value=0)
        self._latch = Pin(latch, Pin.OUT, value=1)
        self._bytes = (len(self.keys) + 7) // 8

    def _read(self):
        states = [False] * len(self.keys)
        self._latch.value(0)                                 # grab every input at once
        sleep_us(1)
        self._latch.value(1)
        for r in range(self._bytes * 8):
            chip, j = divmod(r, 8)
            i = chip * 8 + 7 - j                             # input H comes out first
            if i < len(states):
                states[i] = not self._data.value()           # pressed = low
            self._clock.value(1)                             # shift to the next bit
            self._clock.value(0)
        return states
    
    
if __name__ == "__main__":
    from time import sleep
    
    keys=['C4', 'C#4', 'D4', 'D#4', 'E4', 'F4', 'F#4', 'G4', 'G#4', 'A4', 'A#4', 'B4']
#     select_pins = [4, 3, 2, 1]
#     signal_pins = [0]
#     keyboard = MuxKeyboard(keys = keys, select_pins = select_pins, signal_pins = signal_pins)

    pins = [n for n in range(12)]
    keyboard = PinKeyboard(keys=keys, pins=pins)
    
    while True:
        print(keyboard.pressed())
        sleep(0.1)