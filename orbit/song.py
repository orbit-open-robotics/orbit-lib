import os


class Song:
    """A tune: notes, chords and rests with their lengths.

    Lengths are in beats (1 = a quarter note). The tempo says how many beats
    there are per minute. A Song holds no sound; give it to Piano.play().

        song = Song("Twinkle", tempo=100)
        song.note("C4").note("C4").note("G4").note("G4")
        song.chord(["C4", "E4", "G4"], 2).rest(1)
        piano.play(song)
    """

    def __init__(self, title="", tempo=120):
        self.title = title
        self.tempo = self._check_tempo(tempo)
        self.events = []              # (keys, beats); keys is () for a rest

    # ---- building a song ----------------------------------------------

    def note(self, key, beats=1):
        """Add one note. key is a name like "C4" or "F#3"."""
        return self.chord([key], beats)

    def chord(self, keys, beats=1):
        """Add several keys played together."""
        if isinstance(keys, (str, int)):
            keys = [keys]
        keys = tuple(keys)
        if not keys:
            raise ValueError("a chord needs at least one key (use rest() for silence)")
        for key in keys:
            if isinstance(key, int):
                continue
            # a name that held a space, '+' or ';' would not survive being
            # saved to a file and loaded again
            if not isinstance(key, str) or not key or any(c in key for c in " \t+;:"):
                raise ValueError("not a valid key name: %r" % (key,))
        self._check_beats(beats)
        self.events.append((keys, beats))
        return self

    def rest(self, beats=1):
        """Add a pause."""
        self._check_beats(beats)
        self.events.append(((), beats))
        return self

    # ---- information --------------------------------------------------

    def __len__(self):
        return len(self.events)

    def total_beats(self):
        return sum(beats for _, beats in self.events)

    def keys_used(self):
        """The distinct keys in the song, as a list. Handy for choosing a
        timbre that suits the highest note, for example:
            top = max(SongPlayer.frequency(k) for k in song.keys_used())
        """
        used = []
        for keys, _ in self.events:
            for key in keys:
                if key not in used:
                    used.append(key)
        return used

    def seconds(self, tempo=None):
        """How long the song lasts (not counting the fade-out at the end)."""
        return self.total_beats() * 60 / (tempo or self.tempo)

    # ---- reading and writing text -------------------------------------

    def to_text(self):
        """The song as text, in the same format load() reads."""
        lines = []
        if self.title:
            lines.append("title: " + self.title.replace("\n", " "))
        lines.append("tempo: %g" % self.tempo)
        for keys, beats in self.events:
            name = "+".join(str(k) for k in keys) if keys else "rest"
            lines.append("%s %g" % (name, beats))
        return "\n".join(lines) + "\n"

    @classmethod
    def from_text(cls, text):
        """Build a song from text. Raises ValueError, naming the bad line."""
        song = cls()
        for number, raw in enumerate(text.splitlines(), 1):
            line = raw.strip()
            if not line or line[0] in "#;":
                continue                              # blank line or comment
            try:
                head, colon, value = line.partition(":")
                if colon and head.strip().isalpha():
                    song._set_setting(head.strip().lower(), value.strip())
                else:
                    song._add_line(line.split(";")[0])
            except ValueError as e:
                raise ValueError("line %d: %s" % (number, e))
        return song

    def save(self, path):
        """Write the song to a file on the Pico (folders are made if needed)."""
        Song._make_parent_folders(path)
        with open(path, "w") as f:
            f.write(self.to_text())

    @classmethod
    def load(cls, path):
        """Read a song from a file."""
        with open(path) as f:
            return cls.from_text(f.read())

    # ---- helpers --------------------------------------------------------

    @staticmethod
    def _check_tempo(tempo):
        if not tempo > 0:
            raise ValueError("tempo must be more than zero")
        return tempo

    @staticmethod
    def _check_beats(beats):
        if not beats > 0:
            raise ValueError("a length must be more than zero")

    def _set_setting(self, name, value):
        if name == "title":
            self.title = value
        elif name == "tempo":
            try:
                self.tempo = self._check_tempo(float(value))
            except ValueError:
                raise ValueError("tempo must be a number more than zero, got %r" % value)
        else:
            raise ValueError("unknown setting %r (expected title or tempo)" % name)

    def _add_line(self, text):
        parts = text.split()
        if len(parts) != 2:
            raise ValueError("expected 'NOTE LENGTH' such as 'C4 1', got %r" % text.strip())
        name, length = parts
        beats = Song._parse_beats(length)
        if name.lower() in ("rest", "r"):
            self.rest(beats)
        else:
            self.chord([int(k) if k.isdigit() else k for k in name.split("+")], beats)

    @staticmethod
    def _parse_beats(text):
        """'1', '0.5' and '1/2' all work."""
        try:
            if "/" in text:
                top, bottom = text.split("/")
                return float(top) / float(bottom)
            return float(text)
        except (ValueError, ZeroDivisionError):
            raise ValueError("bad length %r (use a number such as 1, 0.5 or 1/2)" % text)

    @staticmethod
    def _make_parent_folders(path):
        made = "/" if path.startswith("/") else ""
        for piece in path.split("/")[:-1]:
            if not piece:
                continue
            made += piece
            try:
                os.mkdir(made)
            except OSError:
                pass                                      # it is already there
            made += "/"

    def __repr__(self):
        return "<Song %r: %d events, %g beats at %g bpm>" % (
            self.title, len(self.events), self.total_beats(), self.tempo)