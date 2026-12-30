# piano.py -- a SongPlayer that also reads a Keyboard.
#
# Everything about making sound (voices, timbre, play(song)) lives in
# SongPlayer. Piano only adds the keyboard: tick() reads the keys for you.

from orbit.song_player import SongPlayer
from orbit.keyboard import Keyboard, PinKeyboard
from orbit.timbre import Timbre
from orbit.song import Song


class Piano(SongPlayer):
    """Reads a Keyboard and plays the pressed keys using a Timbre.
    It can also play Song objects, as any SongPlayer can."""

    def __init__(self, timbre, keyboard=None, sck=16, ws=17, sd=18,
                 rate=22050, chunk=256, voices=8, shift=3):
        """
        timbre:   a Timbre object (can be swapped later: piano.timbre = ...)
        keyboard: a Keyboard object (can be swapped later: piano.keyboard = ...).
                  Leave it out to pass the pressed keys to tick() yourself.
        sck, ws, sd, voices, shift: as for SongPlayer
        """
        SongPlayer.__init__(self, timbre, sck, ws, sd, rate, chunk,
                            voices, shift)
        self.keyboard = keyboard              # runs the setter below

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

    # ---- playing from the keyboard ------------------------------------

    def tick(self, pressed=None):
        """Make one chunk of sound.

        With a keyboard, the piano reads the keys itself: tick().
        Without one, pass the pressed keys yourself: tick(["C4", "E4"]).
        """
        if pressed is None:
            if self._keyboard is None:
                raise ValueError("no keyboard: pass the pressed keys to tick()")
            pressed = self._keyboard.pressed()
        SongPlayer.tick(self, pressed)

    def run(self):
        """Play forever (until you press Stop / Ctrl-C)."""
        while True:
            self.tick()
            
            
            
def test_play_song():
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
    piano = Piano(Timbre.triangle(decay=2.0))
    print("Playing...")
    piano.play(twinkle)
    print("Done.")
    
    
if __name__ == "__main__":
    keys=['C4', 'C#4', 'D4', 'D#4', 'E4', 'F4', 'F#4', 'G4', 'G#4', 'A4', 'A#4', 'B4']
    pins = [n for n in range(12)]
    keyboard = PinKeyboard(keys=keys, pins=pins)
    piano = Piano(Timbre.triangle(decay=2.0), keyboard=keyboard)
    piano.run()