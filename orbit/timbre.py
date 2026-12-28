import math
import array


class Timbre:
    """A tone color: a harmonic recipe plus how the volume fades."""

    TABLE_SIZE = 256                      # must be a power of two
    TABLE_MASK = TABLE_SIZE - 1
    LEVEL_BITS = 12
    LEVEL_MAX = 1 << LEVEL_BITS           # 4096 = full volume

    def __init__(self, harmonics, decay=1.0, release=0.03):
        """
        harmonics: strengths of the 1st, 2nd, 3rd... harmonic (negative is fine)
        decay:     seconds for a held note to fade to about 37% (must be > 0)
        release:   the same fade after the key is let go (must be > 0)
        """
        self.harmonics = list(harmonics)
        self.decay = decay
        self.release = release
        self.table = self._build_table()
        self._hold_mul = 65536
        self._release_mul = 65536

    # ---- building the wave --------------------------------------------

    def _build_table(self):
        n = self.TABLE_SIZE
        values = []
        for i in range(n):
            s = 0.0
            for h, a in enumerate(self.harmonics): # harmonic number and amp
                if a:
                    s += a * math.sin(2 * math.pi * (h + 1) * i / n)
            values.append(s)
        peak = max(abs(v) for v in values) or 1.0     # scale to full height
        table = array.array('h', [0] * n)
        for i in range(n):
            table[i] = int(32767 * values[i] / peak)
        return table

    # ---- the volume envelope ------------------------------------------

    def prepare(self, chunk_seconds):
        """Call once: turn the fade times into a multiplier per audio chunk."""
        self._hold_mul = int(65536 * math.exp(-chunk_seconds / self.decay))
        self._release_mul = int(65536 * math.exp(-chunk_seconds / self.release))

    def next_level(self, level, held):
        """Volume of a note after one more chunk. Call once per chunk."""
        mul = self._hold_mul if held else self._release_mul
        return (level * mul) >> 16

    # ---- ready-made recipes -------------------------------------------

    @staticmethod
    def _count(highest_note, rate):
        """How many harmonics fit below half the sample rate (no aliasing)."""
        return max(1, min(64, int(rate / 2 / highest_note)))

    @classmethod
    def sine(cls, **kw):
        return cls([1.0], **kw)

    @classmethod
    def sawtooth(cls, highest_note=523, rate=22050, **kw):
        n = cls._count(highest_note, rate)
        return cls([1 / h for h in range(1, n + 1)], **kw)

    @classmethod
    def square(cls, highest_note=523, rate=22050, **kw):
        n = cls._count(highest_note, rate)
        return cls([1 / h if h % 2 else 0 for h in range(1, n + 1)], **kw)

    @classmethod
    def triangle(cls, highest_note=523, rate=22050, **kw):
        n = cls._count(highest_note, rate)
        return cls([(-1) ** ((h - 1) // 2) / (h * h) if h % 2 else 0
                    for h in range(1, n + 1)], **kw)
    

if __name__ == '__main__':
    timbre = Timbre.square()
    for amp in timbre.table:
        print(amp)