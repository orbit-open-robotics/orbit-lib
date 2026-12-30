from machine import I2S, Pin
import array, micropython

NOTE_OFFSETS = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}

# ---------------------------------------------------------------------------
# _fill: mix the sounding voices into one chunk of audio
# ---------------------------------------------------------------------------
#
# Piano.render() calls this once per chunk (256 samples = 11.6 ms at 22050 Hz).
# It adds the voices together one sample at a time and writes the result into
# `buf` as signed 16-bit samples, ready to send to the I2S amp.
#
# Arguments. The arrays are shared with Piano, not copied.
#
#   buf     array('h')  OUTPUT. Room for n signed 16-bit samples; overwritten.
#   n       int         How many samples to make (Piano.chunk).
#   table   array('h')  One cycle of the wave: TABLE_SIZE signed samples
#                       (Timbre.table).
#   tmask   int         TABLE_SIZE - 1 (Timbre.TABLE_MASK). Wraps the table
#                       position back to the start. This only works because
#                       TABLE_SIZE is a power of two.
#   steps   array('I')  Per voice: how far to move through the table for each
#                       sample, in 16.16 fixed point (see below). Read only.
#                       steps = frequency * TABLE_SIZE / sample_rate * 65536
#   phases  array('I')  Per voice: the current position in the table, also in
#                       16.16 fixed point. READ AND UPDATED, so each voice picks
#                       up where it left off in the next chunk (no clicks).
#   levels  array('I')  Per voice: volume from 0 up to 2**lbits (full volume).
#                       Read only. A voice with level 0 is skipped entirely.
#   lbits   int         log2 of full volume (Timbre.LEVEL_BITS, which is 12).
#   shift   int         Headroom: the mixed total is divided by 2**shift.
#   voices  int         How many entries of steps, phases and levels to mix.
#
# For every output sample it does this:
#
#   1. For each voice whose level is above 0:
#        position = (phase >> 16) & tmask     (whole-number part of the phase)
#        total   += (table[position] * level) >> lbits
#        phase   += step                      (move on for the next sample)
#   2. total >>= shift                        (make room for several voices)
#   3. Clamp the total to -32767..32767 and store it in buf.
#
# Fixed point. phase and step store a table position with 16 binary places
# after the point: the top bits are the whole table index and the bottom 16
# bits are the fraction. A step of 3.04 table entries is stored as
# 3.04 * 65536 = 199,229. Shifting right by 16 (phase >> 16) drops the
# fraction to leave the whole index. Whole numbers are far faster than floats
# here. The 32-bit phase wraps around by itself, which is what we want
# because the wave is a repeating loop.
#
# Headroom. One voice at full level can reach +/-32767. With `voices` voices
# at full level the worst case is voices * 32767 >> shift, so 8 voices need
# shift = 3 to be certain of never clipping. A lower shift is louder but may
# distort when many keys are down. The clamp in step 3 stops overflow but
# hard clipping sounds harsh.
#
# Cautions.
#   - It is compiled with @micropython.viper, which does NO bounds checking.
#     buf must hold at least n samples, and steps, phases and levels must hold
#     at least `voices` entries, or it will overwrite other memory and may
#     crash the board. The array types must match: 'h' for buf and table,
#     'I' for steps, phases and levels.
#   - Viper reads a ptr16 as UNSIGNED, so table values above 32767 are really
#     negative numbers. That is what `v -= 65536` fixes.
#   - table[position] * level must stay below 2**31, so level must be below
#     65536 (lbits no more than 16).
#   - A silent voice (level 0) is skipped and its phase stops advancing. This
#     is fine because Piano sets the phase back to 0 when a note starts.
#   - It is a module-level function, not a method, because viper code works
#     on raw numbers and pointers; it cannot use self.steps and so on.
#
# Speed. The time taken is roughly proportional to n * (active voices). It
# must finish well inside one chunk's playing time (11.6 ms for 256 samples at
# 22050 Hz) or the sound will glitch. Time it with time.ticks_us() if you
# change the chunk size, sample rate or number of voices.
#
# Example (this is what Piano.render() does):
#
#   _fill(buf, 256, timbre.table, timbre.TABLE_MASK, steps, phases, levels,
#         timbre.LEVEL_BITS, 3, 8)
#
@micropython.viper
def _fill(buf: ptr16, n: int, table: ptr16, tmask: int, steps: ptr32,
          phases: ptr32, levels: ptr32, lbits: int, shift: int, voices: int):
    for i in range(n):
        total = 0
        for k in range(voices):
            lvl = int(levels[k])
            if lvl > 0:                           # silent voices cost nothing
                p = int(phases[k])
                v = int(table[(p >> 16) & tmask])
                if v > 32767:
                    v -= 65536                    # table values are signed
                total += (v * lvl) >> lbits       # scale by the voice's volume
                phases[k] = p + int(steps[k])
        total = total >> shift
        if total > 32767:
            total = 32767
        if total < -32767:
            total = -32767
        buf[i] = total


class Piano:
    """Reads a Keyboard and plays the pressed keys using a Timbre."""

    LOWEST = 21        # A0, the lowest key on a piano
    HIGHEST = 108      # C8, the highest

    def __init__(self, timbre, keyboard=None, sck=10, ws=11, sd=9,
                 rate=22050, chunk=256, voices=8, shift=3):
        """
        timbre:   a Timbre object (can be swapped later: piano.timbre = ...)
        keyboard: a Keyboard object (can be swapped later: piano.keyboard = ...).
                  Leave it out to pass the pressed keys to tick() yourself.
        sck, ws, sd: the I2S pins (ws must be sck + 1)
        rate:     samples per second
        chunk:    # of audio samples the piano makes at a time. Lasts chunk / rate
        voices:   how many notes can sound at once
        shift:    volume headroom; a bigger number is quieter. total is divided by 2**shift
        """
        self.rate = rate
        self.chunk = chunk 
        self.nvoices = voices
        self.shift = shift
        self.audio = I2S(0, sck=Pin(sck), ws=Pin(ws), sd=Pin(sd),
                         mode=I2S.TX, bits=16, format=I2S.MONO,
                         rate=rate, ibuf=2048)
        self.buf = array.array('h', [0] * chunk)      # holds the samples for a chunk
        self.steps = array.array('I', [0] * voices)   # size of steps in the wave table (based on freq)
        self.phases = array.array('I', [0] * voices)  # cumulative phase in the wave table
        self.levels = array.array('I', [0] * voices)  # controls the amplitude envelope
        self.voice_key = [None] * voices      # which key each voice is playing
        self.held = [False] * voices          # is that key still down?
        self._numbers = {}                    # remembers name -> key number
        self.timbre = timbre                  # these two run the setters below
        self.keyboard = keyboard

    # ---- the assignable timbre ----------------------------------------

    @property
    def timbre(self):
        return self._timbre

    @timbre.setter
    def timbre(self, timbre):
        timbre.prepare(self.chunk / self.rate)
        self._timbre = timbre

    # ---- the assignable keyboard --------------------------------------

    @property
    def keyboard(self):
        return self._keyboard

    @keyboard.setter
    def keyboard(self, keyboard):
        if keyboard is not None:
            for key in keyboard.keys:             # catch a bad key name now,
                self._number(key)                 # not in the middle of a song
        self._keyboard = keyboard

    # ---- key names and pitches ----------------------------------------

    @staticmethod
    def key_number(key):
        """'A4' -> 69, 'C#4' -> 61, 'Bb3' -> 58. Whole numbers pass through."""
        if isinstance(key, int):
            return key
        try:
            n = NOTE_OFFSETS[key[0].upper()]
            i = 1
            if key[i] == '#':
                n += 1
                i += 1
            elif key[i] == 'b':
                n -= 1
                i += 1
            return 12 * (int(key[i:]) + 1) + n
        except (KeyError, IndexError, ValueError):
            raise ValueError("not a piano key: %r" % (key,))

    @staticmethod
    def frequency(key):
        """Pitch in Hz, with A4 = 440."""
        return 440 * 2 ** ((Piano.key_number(key) - 69) / 12)

    def _number(self, key):
        n = self._numbers.get(key)
        if n is None:
            n = Piano.key_number(key)
            if not Piano.LOWEST <= n <= Piano.HIGHEST:
                raise ValueError("not a piano key: %r" % (key,))
            self._numbers[key] = n
        return n

    # ---- voice handling -----------------------------------------------

    def _find(self, key):
        for v in range(self.nvoices):
            if self.voice_key[v] == key:
                return v
        return None

    def _allocate(self):
        for v in range(self.nvoices):             # a free voice, if any
            if self.voice_key[v] is None:
                return v
        best, best_score = 0, None                # otherwise steal the quietest,
        for v in range(self.nvoices):             # preferring keys already let go
            score = self.levels[v]
            if self.held[v]:
                score += self._timbre.LEVEL_MAX + 1
            if best_score is None or score < best_score:
                best, best_score = v, score
        return best

    def _start(self, v, key):
        t = self._timbre
        self.voice_key[v] = key
        self.held[v] = True
        self.phases[v] = 0                        # begin at zero: no click
        self.levels[v] = t.LEVEL_MAX
        self.steps[v] = int(Piano.frequency(key) * t.TABLE_SIZE
                            / self.rate * 65536)

    # ---- the main interface -------------------------------------------

    def update(self, pressed):
        """Tell the piano which keys are down right now (names or numbers)."""
        keys = set(self._number(k) for k in pressed)
        started = set()

        for key in keys:                          # new presses
            v = self._find(key)
            if v is None or not self.held[v]:
                if v is None:
                    v = self._allocate()
                self._start(v, key)
                started.add(v)

        for v in range(self.nvoices):             # fade every sounding voice
            key = self.voice_key[v]
            if key is None or v in started:
                continue
            self.held[v] = key in keys
            self.levels[v] = self._timbre.next_level(self.levels[v],
                                                     self.held[v])
            if self.levels[v] == 0 and not self.held[v]:
                self.voice_key[v] = None          # finished, so free it

    def render(self):
        """Make one chunk of sound and send it to the amp."""
        t = self._timbre
        _fill(self.buf, self.chunk, t.table, t.TABLE_MASK, self.steps,
              self.phases, self.levels, t.LEVEL_BITS, self.shift,
              self.nvoices)
        self.audio.write(self.buf)

    def tick(self, pressed=None):
        """Make one chunk of sound.

        With a keyboard, the piano reads the keys itself: tick().
        Without one, pass the pressed keys yourself: tick(["C4", "E4"]).
        """
        if pressed is None:
            if self._keyboard is None:
                raise ValueError("no keyboard: pass the pressed keys to tick()")
            pressed = self._keyboard.pressed()
        self.update(pressed)
        self.render()

    def run(self):
        """Play forever (until you press Stop / Ctrl-C)."""
        while True:
            self.tick()
            

if __name__ == '__main__':
    from timbre import Timbre
    from keyboard import MuxKeyboard

    keys=['C4', 'C#4', 'D4', 'D#4', 'E4', 'F4', 'F#4', 'G4', 'G#4', 'A4', 'A#4', 'B4']
    select_pins = [4, 3, 2, 1]
    signal_pins = [0]
    keyboard = MuxKeyboard(keys = keys, select_pins = select_pins, signal_pins = signal_pins)
    timbre = Timbre.sawtooth(highest_note=Piano.frequency("B4"), decay=0.8)

    Piano(timbre, keyboard).run()