# songplayer.py -- plays Song objects (and any list of pressed keys) through the amp.

from machine import I2S, Pin
import array, micropython
from orbit.timbre import Timbre
from orbit.song import Song

NOTE_OFFSETS = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}


# ---------------------------------------------------------------------------
# _fill: mix the sounding voices into one chunk of audio
# ---------------------------------------------------------------------------
#
# SongPlayer.render() calls this once per chunk (256 samples = 11.6 ms at 22050 Hz).
# It adds the voices together one sample at a time and writes the result into
# `buf` as signed 16-bit samples, ready to send to the I2S amp.
#
# Arguments. The arrays are shared with SongPlayer, not copied.
#
#   buf     array('h')  OUTPUT. Room for n signed 16-bit samples; overwritten.
#   n       int         How many samples to make (SongPlayer.chunk).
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
#     is fine because SongPlayer sets the phase back to 0 when a note starts.
#   - It is a module-level function, not a method, because viper code works
#     on raw numbers and pointers; it cannot use self.steps and so on.
#
# Speed. The time taken is roughly proportional to n * (active voices). It
# must finish well inside one chunk's playing time (11.6 ms for 256 samples at
# 22050 Hz) or the sound will glitch. Time it with time.ticks_us() if you
# change the chunk size, sample rate or number of voices.
#
# Example (this is what SongPlayer.render() does):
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


class SongPlayer:
    """Plays Song objects using a Timbre. Piano builds on this."""

    LOWEST = 21        # A0, the lowest key on a piano
    HIGHEST = 108      # C8, the highest

    def __init__(self, timbre=None, sck=16, ws=17, sd=18,
                 rate=22050, chunk=256, voices=8, shift=3):
        """
        timbre: the Timbre to play with unless play() is given another
                (can be swapped later: player.timbre = ...).
                Leave it out for a plain sine wave.
        sck, ws, sd: the I2S pins (ws must be sck + 1)
        sck -> BCLK  clock
        ws  -> LRC   word select
        sd  -> DIN   data
        voices: how many notes can sound at once (chords use one each)
        shift:  volume headroom; a bigger number is quieter
        """
        self.rate = rate
        self.chunk = chunk
        self.nvoices = voices
        self.shift = shift
        self.audio = I2S(0, sck=Pin(sck), ws=Pin(ws), sd=Pin(sd),
                         mode=I2S.TX, bits=16, format=I2S.MONO,
                         rate=rate, ibuf=2048)
        self.buf = array.array('h', [0] * chunk)
        self.steps = array.array('I', [0] * voices)
        self.phases = array.array('I', [0] * voices)
        self.levels = array.array('I', [0] * voices)
        self.voice_key = [None] * voices      # which key each voice is playing
        self.held = [False] * voices          # is that key still down?
        self._numbers = {}                    # remembers name -> key number
        self.timbre = Timbre.sine() if timbre is None else timbre   # runs the setter below

    # ---- the assignable timbre ----------------------------------------

    @property
    def timbre(self):
        return self._timbre

    @timbre.setter
    def timbre(self, timbre):
        timbre.prepare(self.chunk / self.rate)
        self._timbre = timbre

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
        return 440 * 2 ** ((SongPlayer.key_number(key) - 69) / 12)

    def _number(self, key):
        n = self._numbers.get(key)
        if n is None:
            n = SongPlayer.key_number(key)
            if not SongPlayer.LOWEST <= n <= SongPlayer.HIGHEST:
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
        self.steps[v] = int(SongPlayer.frequency(key) * t.TABLE_SIZE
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

    def tick(self, pressed):
        """Make one chunk of sound with these keys down: tick(["C4", "E4"])."""
        self.update(pressed)
        self.render()

    # ---- playing a Song -----------------------------------------------

    def play(self, song, timbre=None, tempo=None, articulation=0.9):
        """Play a Song from start to finish. Waits until it is done.

        timbre:       a Timbre to use for this song only. The player's own
                      timbre is put back afterwards. Leave it out to play
                      with the timbre the player already has.
        tempo:        beats per minute. Leave it out to use the song's own.
        articulation: the fraction of each note's length that the key stays
                      down; the rest of the time it is let go. This is what
                      lets two notes of the same pitch in a row be heard as
                      two notes. Use 1 to hold every note for its full length.

        Every key name is checked before the first sound, so a typo in a song
        raises a ValueError straight away.
        """
        tempo = song.tempo if tempo is None else tempo
        if not tempo > 0:
            raise ValueError("tempo must be more than zero")
        if not 0 < articulation <= 1:
            raise ValueError("articulation must be above 0 and at most 1")
        for number, (keys, beats) in enumerate(song.events, 1):
            for key in keys:
                try:
                    self._number(key)
                except ValueError as e:
                    raise ValueError("note %d of the song: %s" % (number, e))

        previous = self._timbre
        if timbre is not None:
            self.timbre = timbre
        try:
            chunks_per_beat = 60 / tempo * self.rate / self.chunk
            exact = 0.0        # where the song should be now, in chunks
            played = 0         # chunks made so far
            for keys, beats in song.events:
                exact += beats * chunks_per_beat
                total = round(exact) - played      # rounding the running total,
                played += total                    # not each note, stops the
                held = 0                           # timing drifting over a song
                if keys:
                    held = total
                    if articulation < 1 and total > 1:
                        held = min(max(1, int(total * articulation)), total - 1)
                for _ in range(held):
                    self.tick(keys)
                for _ in range(total - held):
                    self.tick(())
            self._fade_out()
        finally:
            if timbre is not None:
                self.timbre = previous

    def _fade_out(self, max_seconds=10):
        """Keep playing silence until every released note has died away."""
        for _ in range(int(max_seconds * self.rate / self.chunk)):
            if all(k is None for k in self.voice_key):
                break
            self.tick(())


# ---------------------------------------------------------------------------
# Built-in test: run this file (for example, press Run in Thonny) to hear it.
# Needs the amp wired as in SongPlayer's defaults: BCLK=GP16, LRC=GP17, DIN=GP18.
# ---------------------------------------------------------------------------

if __name__ == "__main__":

    # The first two lines of "Twinkle, Twinkle, Little Star", ending on a chord.
    twinkle = Song("Twinkle", tempo=100)
    for name in ("C4", "C4", "G4", "G4", "A4", "A4"):
        twinkle.note(name)
    twinkle.note("G4", 2)
    for name in ("F4", "F4", "E4", "E4", "D4", "D4"):
        twinkle.note(name)
    twinkle.rest(0.5)
    twinkle.chord(["C4", "E4", "G4"], 3)

    print(twinkle)
    player = SongPlayer(Timbre.triangle(decay=2.0))
    print("Playing...")
    player.play(twinkle)
    print("Done.")