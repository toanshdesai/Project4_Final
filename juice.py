"""Game feel: the sounds, particles and little animations that make actions feel good.

Nothing in here changes the rules of the game. It only reacts to what happened.

  Sounds    every sound effect. There are no audio files: each sound is a list
            of numbers (a wave) worked out with numpy when the game starts, in
            a soft chiptune style (square and triangle waves) to suit the art.
  Effects   short-lived things drawn on top of the screen: text that floats up
            ("+$126"), square particles, drips, confetti, screen shake, a flash.
  Counter   a number that counts up to its target instead of jumping (money).
  Tween     a value that glides from A to B, using one of the easing functions.
  day_feedback(...)  one call that fires the right mix for a finished day.

How a sound is made: a note is a wave that repeats `frequency` times a second.
A square wave jumps between +1 and -1 (the classic 8-bit buzz); a triangle wave
ramps up and down (softer, like a flute). Each note is multiplied by an
"envelope", a curve that starts loud and dies away, so it sounds like a pluck
rather than a continuous beep. The first and last few milliseconds always fade,
because a wave that starts or stops suddenly makes a click.

Run   .venv/bin/python juice.py   to write every sound to .studio/shots/juice/
as a .wav file and print its length and loudness (a check that needs no speakers).
"""

import math
import random
import time
import wave as wave_file
from pathlib import Path

import numpy as np
import pygame

from uikit import INK, PINK, MINT, CREAM, YELLOW, RED, ORANGE, BLUE, WHITE, SCALE, VIEW_W, VIEW_H, font, money

RATE = 44100                    # samples per second we ask the sound card for
FADE = 0.005                    # seconds of fade at each end of every note (stops clicks)


# ---------------------------------------------------------------- easing

def clamp01(t):
    """Keep t between 0 and 1."""
    return max(0.0, min(1.0, t))


def ease_out(t):
    """0 to 1, fast at first then slowing to a stop."""
    t = clamp01(t)
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    """0 to 1, slow start, fast middle, slow stop."""
    t = clamp01(t)
    return 4 * t ** 3 if t < 0.5 else 1 - (2 - 2 * t) ** 3 / 2


def bounce(t):
    """0 to 1, landing like a dropped ball that bounces a few times."""
    t = clamp01(t)
    if t < 4 / 11:
        return 7.5625 * t * t
    if t < 8 / 11:
        t -= 6 / 11
        return 7.5625 * t * t + 0.75
    if t < 10 / 11:
        t -= 9 / 11
        return 7.5625 * t * t + 0.9375
    t -= 10.5 / 11
    return 7.5625 * t * t + 0.984375


class Tween:
    """A value that glides from `start` to `end` over `time` seconds.

    tween = Tween(0, 100, 0.5, ease_out);  each frame: x = tween.update(seconds)
    """

    def __init__(self, start, end, time=0.4, ease=ease_out):
        self.start, self.end, self.time, self.ease = start, end, max(time, 1e-6), ease
        self.age = 0.0
        self.value = start
        self.done = False

    def update(self, seconds):
        self.age += seconds
        self.done = self.age >= self.time
        self.value = self.end if self.done else self.start + (self.end - self.start) * self.ease(self.age / self.time)
        return self.value


class Counter:
    """A number that counts towards its target, for money totals.

    counter.set(340);  each frame: if counter.update(seconds): sounds.play("coin")
    Draw counter.shown (a whole number).
    """

    def __init__(self, value=0):
        self.value = float(value)       # where the count is right now
        self.shown = int(round(value))  # the whole number to draw
        self.start = self.target = float(value)
        self.time = 1.0
        self.age = 0.0
        self.done = True

    def set(self, target, time=0.8):
        """Start counting from the current value to `target` over `time` seconds (0 = jump)."""
        self.start, self.target = self.value, float(target)
        self.time, self.age = time, 0.0
        self.done = False
        if time <= 0 or self.start == self.target:
            self.update(0)

    def update(self, seconds):
        """Advance. Returns True on frames where the shown whole number changed."""
        if self.done:
            return False
        self.age += seconds
        if self.time <= 0 or self.age >= self.time:
            self.value, self.done = self.target, True
        else:
            self.value = self.start + (self.target - self.start) * ease_out(self.age / self.time)
        before = self.shown
        self.shown = int(round(self.value))
        return self.shown != before


# ---------------------------------------------------------------- making sounds

NOTE_STEPS = {"C": -9, "D": -7, "E": -5, "F": -4, "G": -2, "A": 0, "B": 2}


def pitch(name):
    """Frequency in Hz of a note such as "C5", "F#4" or "Eb5". A4 is 440 Hz.

    Each semitone up multiplies the frequency by the 12th root of 2, so 12
    semitones (an octave) doubles it.
    """
    steps = NOTE_STEPS[name[0]] + name.count("#") - name.count("b")
    octave = int(name[-1])
    return 440.0 * 2 ** ((steps + 12 * (octave - 4)) / 12)


def tone(freq, seconds, shape="square", freq_end=None, decay=3.0, rate=RATE):
    """One note as an array of numbers between -1 and 1.

    shape     "square", "triangle", "sine" or "noise"
    freq_end  if given, the pitch slides from freq to freq_end
    decay     how quickly the note dies away (0 = stays at full volume)
    """
    count = max(1, int(seconds * rate))
    freqs = np.linspace(freq, freq if freq_end is None else freq_end, count)
    cycles = np.cumsum(freqs) / rate        # how many whole waves have gone by at each sample
    part = cycles % 1.0                     # how far through the current wave, 0 to 1
    if shape == "square":
        samples = np.where(part < 0.5, 1.0, -1.0)
        # Average each sample with its neighbours: rounds the sharp corners so it is less harsh.
        samples = np.convolve(samples, np.ones(7) / 7, mode="same")
    elif shape == "triangle":
        samples = 4 * np.abs(part - 0.5) - 1
    elif shape == "sine":
        samples = np.sin(2 * np.pi * cycles)
    else:
        samples = np.random.default_rng(7).uniform(-1, 1, count)

    # The envelope: die away over the note, and fade the very start and end.
    time_share = np.arange(count) / count
    envelope = np.exp(-decay * time_share)
    fade = min(int(FADE * rate), count // 2)
    if fade > 0:
        envelope[:fade] *= np.linspace(0, 1, fade)
        envelope[-fade:] *= np.linspace(1, 0, fade)
    return samples * envelope


def silence(seconds, rate=RATE):
    return np.zeros(int(seconds * rate))


def tune(notes, shape="square", decay=3.0, rate=RATE):
    """Notes played one after another. notes = [("C5", 0.1), (None, 0.05), ...]; None is a rest."""
    parts = []
    for name, seconds in notes:
        if name is None:
            parts.append(silence(seconds, rate))
        else:
            parts.append(tone(pitch(name), seconds, shape, decay=decay, rate=rate))
    return np.concatenate(parts)


def mix(*sounds):
    """Play several sounds at the same time (add them; shorter ones are padded with silence)."""
    total = np.zeros(max(len(s) for s in sounds))
    for s in sounds:
        total[:len(s)] += s
    return total


def bell(name, seconds, rate=RATE):
    """A soft chime: a triangle note with a quieter copy one octave up."""
    return mix(tone(pitch(name), seconds, "triangle", decay=4.0, rate=rate),
               0.3 * tone(pitch(name) * 2, seconds, "sine", decay=6.0, rate=rate))


def make_sounds(rate=RATE):
    """Build every sound effect. Returns {name: array of numbers between -1 and 1}.

    Each entry below is (loudest level, wave). After building, each wave is
    scaled so its loudest point is exactly that level: this keeps repeated
    sounds quiet and guarantees nothing is too loud to store (clipping).
    """
    r = rate
    recipes = {}

    # Menus
    recipes["click"] = (0.16, tone(pitch("E6"), 0.035, "square", decay=4, rate=r))
    recipes["select"] = (0.22, tune([("E5", 0.06), ("B5", 0.12)], "square", 3, r))
    recipes["back"] = (0.20, tune([("B4", 0.06), ("E4", 0.12)], "square", 3, r))
    recipes["error"] = (0.22, tune([("G2", 0.09), (None, 0.03), ("Eb2", 0.16)], "square", 1.5, r))

    # Loading scoops: a little slide up or down
    recipes["scoop_up"] = (0.30, tone(520, 0.09, "triangle", freq_end=780, decay=2, rate=r))
    recipes["scoop_down"] = (0.30, tone(780, 0.09, "triangle", freq_end=520, decay=2, rate=r))

    # The truck: five low putts, each a little higher as it pulls away
    putts = []
    for step in range(5):
        putts.append(tone(62 + 7 * step, 0.07, "square", freq_end=50 + 7 * step, decay=4, rate=r))
        putts.append(silence(0.035, r))
    recipes["engine"] = (0.30, np.concatenate(putts))
    recipes["arrive"] = (0.28, np.concatenate([bell("G5", 0.12, r), bell("C6", 0.30, r)]))

    # The day's result
    recipes["sale"] = (0.22, tune([("C6", 0.05), ("E6", 0.05), ("G6", 0.14)], "square", 3, r))
    recipes["coin"] = (0.14, mix(tone(pitch("E6"), 0.07, "triangle", decay=5, rate=r),
                                 0.4 * tone(pitch("E7"), 0.07, "square", decay=8, rate=r)))
    recipes["melt"] = (0.30, tone(pitch("A4"), 0.55, "triangle", freq_end=pitch("C3"), decay=1.5, rate=r))
    recipes["runout"] = (0.22, tune([("A5", 0.09), (None, 0.05), ("A5", 0.09)], "square", 1, r))
    recipes["shared"] = (0.24, np.concatenate([tone(pitch("G5"), 0.10, "square", decay=2, rate=r),
                                               tone(pitch("E5"), 0.20, "square", freq_end=pitch("D5"), decay=2.5, rate=r)]))

    # Stars: the same chime, higher each time, with a tiny sparkle on top
    for number, name in enumerate(["C6", "E6", "G6"], start=1):
        sparkle = np.concatenate([silence(0.04, r), 0.35 * tone(pitch(name) * 2, 0.12, "square", decay=6, rate=r)])
        recipes[f"star{number}"] = (0.26, mix(bell(name, 0.32, r), sparkle))
    recipes["star"] = recipes["star1"]

    # Bigger moments
    fanfare = tune([("C5", 0.09), ("E5", 0.09), ("G5", 0.09), ("C6", 0.16), ("G5", 0.09), ("C6", 0.42)], "square", 2, r)
    under = np.concatenate([silence(0.27, r), 0.6 * tune([("E5", 0.16), ("E5", 0.09), ("G5", 0.42)], "triangle", 2, r)])
    recipes["achievement"] = (0.26, mix(fanfare, under))

    drawer = 0.5 * tone(0, 0.03, "noise", decay=5, rate=r)          # the "ka" of ka-ching
    recipes["buy"] = (0.26, np.concatenate([drawer, bell("E6", 0.08, r), bell("A6", 0.34, r)]))

    climb = tune([("C5", 0.11), ("E5", 0.11), ("G5", 0.11), ("C6", 0.11), ("E6", 0.11)], "square", 2, r)
    chord = mix(tone(pitch("C5"), 0.6, "triangle", decay=3, rate=r), tone(pitch("E5"), 0.6, "triangle", decay=3, rate=r),
                tone(pitch("G5"), 0.6, "triangle", decay=3, rate=r), 0.6 * tone(pitch("C6"), 0.6, "square", decay=3, rate=r))
    recipes["win"] = (0.28, np.concatenate([climb, chord]))
    recipes["lose"] = (0.28, np.concatenate([tune([("G4", 0.2), ("F4", 0.2), ("Eb4", 0.2)], "triangle", 2, r),
                                             tone(pitch("D4"), 0.55, "triangle", freq_end=pitch("B3"), decay=2, rate=r)]))

    # The A* flood: so short and quiet that 20 a second is a soft patter
    recipes["search_tick"] = (0.07, tone(1500, 0.018, "triangle", decay=4, rate=r))

    # Title screen: an original music-box tune in a lilting long-short rhythm
    long, short = 0.26, 0.13
    melody = [("G5", long), ("E5", short), ("C5", long), ("E5", short), ("G5", long), ("A5", short), ("G5", long + short),
              ("F5", long), ("D5", short), ("B4", long), ("D5", short), ("G5", long), ("E5", short), ("C5", long + long)]
    recipes["jingle"] = (0.22, np.concatenate([bell(name, seconds, r) for name, seconds in melody]))

    sounds = {}
    for name, (level, samples) in recipes.items():
        sounds[name] = samples * (level / np.max(np.abs(samples)))
    return sounds


# Sounds that get asked for many times a second are not restarted more often than this.
MIN_GAP = {"coin": 0.055, "search_tick": 0.045, "click": 0.03, "scoop_up": 0.04, "scoop_down": 0.04}


class Sounds:
    """Every sound effect, ready to play by name.

    sounds = Sounds();  sounds.play("sale");  sounds.toggle()
    If the computer has no working sound card, every method quietly does nothing.
    """

    def __init__(self, enabled=True):
        self.enabled = enabled
        self.ready = False              # True once the sound card and all sounds are set up
        self.clips = {}                 # name -> pygame.mixer.Sound
        self.last_played = {}           # name -> the time it was last started
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(RATE, -16, 1, 512)
            # The sound card may not give exactly what was asked for, so look at what it opened with.
            rate, sample_format, channels = pygame.mixer.get_init()
            if sample_format != -16:
                return                  # only signed 16-bit numbers are handled; stay silent
            for name, samples in make_sounds(rate).items():
                whole = (samples * 32767).astype(np.int16)
                if channels > 1:        # stereo wants one column per speaker
                    whole = np.repeat(whole[:, None], channels, axis=1)
                self.clips[name] = pygame.sndarray.make_sound(np.ascontiguousarray(whole))
            self.ready = True
        except Exception:               # no sound device: carry on in silence
            self.clips = {}

    def names(self):
        return sorted(self.clips)

    def play(self, name):
        """Play a sound by name. Returns True if it actually started."""
        if not (self.enabled and self.ready) or name not in self.clips:
            return False
        now = time.monotonic()
        if now - self.last_played.get(name, -10.0) < MIN_GAP.get(name, 0.0):
            return False
        self.last_played[name] = now
        try:
            self.clips[name].play()
        except Exception:
            return False
        return True

    def stop(self, name=None):
        """Stop one sound (for example the title jingle), or all of them."""
        try:
            if name is None:
                if self.ready:
                    pygame.mixer.stop()
            elif name in self.clips:
                self.clips[name].stop()
        except Exception:
            pass

    def toggle(self):
        """Switch sound on or off. Returns the new setting."""
        self.enabled = not self.enabled
        if not self.enabled:
            self.stop()
        return self.enabled


# ---------------------------------------------------------------- effects

SCOOP_COLOURS = [PINK, MINT, CREAM]
PARTY_COLOURS = [PINK, MINT, YELLOW, BLUE, ORANGE, CREAM]
OUTLINE = 2                     # dark edge around float text and particles, in screen pixels


def snap_size(size):
    """Round a particle size to a whole number of art pixels (at least one)."""
    return max(SCALE, int(round(size / SCALE)) * SCALE)


def outlined_text(string, size, colour, plate=False):
    """Text with a dark edge all round, so it reads over the busy town art.

    Big text gets a thicker edge (one whole art pixel). plate=True puts the
    text on a solid dark label instead, for small print over busy places.
    """
    face = font(size).render(str(string), False, colour)
    if plate:
        image = pygame.Surface((face.get_width() + 12, face.get_height() + 8), pygame.SRCALPHA)
        image.fill(INK)
        image.blit(face, (6, 4))
        return image
    edge = font(size).render(str(string), False, INK)
    thick = SCALE if size in ("big", "huge") else OUTLINE
    image = pygame.Surface((face.get_width() + 2 * thick, face.get_height() + 2 * thick), pygame.SRCALPHA)
    for dx in range(0, 2 * thick + 1, 2):       # stamp the dark copy all around the middle
        for dy in range(0, 2 * thick + 1, 2):
            image.blit(edge, (dx, dy))
    image.blit(face, (thick, thick))
    return image


class Effects:
    """Short-lived visual feedback, drawn on top of everything, in screen pixels.

    Each frame:  effects.update(seconds)  then, after drawing the screen,  effects.draw(screen).
    When blitting the town, add effects.offset() to its position for screen shake.
    """

    def __init__(self):
        self.clear()

    def clear(self):
        """Remove everything at once (for example when changing screen)."""
        self.particles = []     # each is a list: [x, y, vx, vy, age, life, size, colour, gravity]
        self.texts = []         # each is a dict, see float_text
        self.cues = []          # sounds waiting to play: [seconds left, sounds, name]
        self.shake_strength = self.shake_time = self.shake_left = 0.0
        self.shake_now = (0, 0)
        self.flash_colour, self.flash_time, self.flash_left, self.flash_rect = None, 0.0, 0.0, None
        self.flash_surface = None

    # ---- things to start

    def float_text(self, text, pos, colour, size="mid", rise=40, life=1.2, delay=0.0, plate=False):
        """Text centred on pos that pops slightly bigger, rises `rise` pixels and fades.

        It has a dark outline; plate=True gives it a solid dark label instead.
        """
        self.texts.append({"image": outlined_text(text, size, colour, plate), "x": pos[0], "y": pos[1],
                           "rise": rise, "life": life, "age": -delay})

    def burst(self, pos, colours, count=14, speed=180, gravity=420, life=0.9, size=6, delay=0.0):
        """Square particles thrown out from pos in all directions (mostly upwards), then falling."""
        size = snap_size(size)
        for _ in range(int(count)):
            angle = random.uniform(0, 2 * math.pi)
            push = speed * random.uniform(0.35, 1.0)
            self.particles.append([pos[0], pos[1], math.cos(angle) * push, math.sin(angle) * push - speed * 0.5,
                                   -delay, life * random.uniform(0.6, 1.0), size, random.choice(colours), gravity])

    def drip(self, pos, colour, count=5, delay=0.0):
        """A few slow drops falling from pos one after another, for melted scoops."""
        for number in range(int(count)):
            x = pos[0] + random.randint(-6, 6) * SCALE
            self.particles.append([x, pos[1], 0.0, random.uniform(15, 40), -delay - number * 0.09,
                                   random.uniform(0.7, 1.0), 2 * SCALE, colour, 260])

    def confetti(self, rect, count=60):
        """Coloured squares fluttering down through rect, for three stars and achievements."""
        rect = pygame.Rect(rect)
        for _ in range(int(count)):
            fall = random.uniform(160, 300)
            self.particles.append([random.uniform(rect.left, rect.right), rect.top, random.uniform(-40, 40), fall,
                                   -random.uniform(0, 0.6), rect.height / fall, random.choice([SCALE, 2 * SCALE]),
                                   random.choice(PARTY_COLOURS), 0])

    def shake(self, strength=6, time=0.25):
        """Jolt the view by up to `strength` pixels, dying away over `time` seconds."""
        self.shake_strength, self.shake_time, self.shake_left = strength, time, time

    def offset(self):
        """(dx, dy) to add when blitting the town this frame. (0, 0) when not shaking."""
        return self.shake_now

    def flash(self, colour, time=0.15, rect=None):
        """A brief see-through tint over the town view (or over `rect`), fading out."""
        self.flash_colour, self.flash_time, self.flash_left = colour, time, time
        self.flash_rect = pygame.Rect(rect if rect is not None else (0, 0, VIEW_W, VIEW_H))

    def cue(self, sounds, name, delay=0.0):
        """Play a sound after `delay` seconds, so several sounds do not land on top of each other."""
        if sounds is not None:
            self.cues.append([delay, sounds, name])

    # ---- every frame

    def update(self, seconds):
        for cue in self.cues:
            cue[0] -= seconds
            if cue[0] <= 0:
                cue[1].play(cue[2])
        self.cues = [cue for cue in self.cues if cue[0] > 0]

        alive = []
        for p in self.particles:
            p[4] += seconds                         # age (negative means it has not started yet)
            if p[4] < 0:
                alive.append(p)
            elif p[4] < p[5]:
                p[3] += p[8] * seconds              # gravity pulls the downward speed up
                p[0] += p[2] * seconds
                p[1] += p[3] * seconds
                alive.append(p)
        self.particles = alive

        for text in self.texts:
            text["age"] += seconds
        self.texts = [text for text in self.texts if text["age"] < text["life"]]

        if self.shake_left > 0:
            self.shake_left = max(0.0, self.shake_left - seconds)
            reach = self.shake_strength * self.shake_left / self.shake_time
            self.shake_now = (round(random.uniform(-reach, reach)), round(random.uniform(-reach, reach)))
        else:
            self.shake_now = (0, 0)
        self.flash_left = max(0.0, self.flash_left - seconds)

    def draw(self, screen):
        if self.flash_left > 0:
            if self.flash_surface is None or self.flash_surface.get_size() != self.flash_rect.size:
                self.flash_surface = pygame.Surface(self.flash_rect.size)
            self.flash_surface.fill(self.flash_colour)
            self.flash_surface.set_alpha(int(110 * self.flash_left / self.flash_time))
            screen.blit(self.flash_surface, self.flash_rect)

        fill = screen.fill
        for x, y, _, _, age, life, size, colour, _ in self.particles:
            if age < 0:
                continue
            if age > life * 0.7 and size > SCALE:   # shrink near the end instead of fading: stays crisp
                size -= SCALE
            left = int(x) // SCALE * SCALE - size // 2      # snapped to the art's pixel grid
            top = int(y) // SCALE * SCALE - size // 2
            fill(INK, (left - OUTLINE, top - OUTLINE, size + 2 * OUTLINE, size + 2 * OUTLINE))
            fill(colour, (left, top, size, size))

        for text in self.texts:
            age = text["age"]
            if age < 0:
                continue
            image = text["image"]
            share = age / text["life"]
            if age < 0.15:                          # the pop: starts 1.5x bigger and settles
                grow = 1.5 - 0.5 * ease_out(age / 0.15)
                image = pygame.transform.scale(image, (int(image.get_width() * grow), int(image.get_height() * grow)))
            if share > 0.65:                        # fade out over the last third
                image.set_alpha(int(255 * (1 - share) / 0.35))
            else:
                image.set_alpha(255)
            y = text["y"] - text["rise"] * ease_out(share)
            screen.blit(image, image.get_rect(center=(int(text["x"]), int(y))))

    def busy(self):
        """True while anything is still alive (handy for 'wait until the effects finish')."""
        return bool(self.particles or self.texts or self.cues or self.shake_left > 0 or self.flash_left > 0)


# ---------------------------------------------------------------- one call for a finished day

def day_feedback(result, truck_pos, effects, sounds=None):
    """Fire the right mix of effects and sounds for one day's result (the dict from Week.play).

    truck_pos is the truck's screen pixel. The size of everything follows the
    size of the day: a $20 day is a small pop, a $400 day is a party.
    Returns the seconds until the last sound starts (the lead can wait that long).
    """
    x, y = truck_pos
    profit = result["profit"]
    size_of_day = clamp01(abs(profit) / 400)        # 0 = nothing much, 1 = a huge day

    # The headline: profit floating up from the truck.
    text_size = "mid" if abs(profit) < 100 else "big" if abs(profit) < 300 else "huge"
    effects.float_text(money(profit), (x, y - 64), MINT if profit >= 0 else RED, text_size,
                       rise=40 + 30 * size_of_day, life=1.2 + 0.6 * size_of_day)

    # Scoops flying out: more of them, and faster, the more were sold.
    sold = result["sold"]
    if sold > 0:
        effects.burst((x, y - 16), SCOOP_COLOURS, count=min(4 + sold // 6, 50), speed=120 + 160 * size_of_day)

    if profit >= 0:
        effects.cue(sounds, "sale" if sold > 0 else "click")
        if profit >= 300:                           # a party day
            effects.confetti((0, 0, VIEW_W, VIEW_H), 70)
            effects.burst((x, y - 16), [YELLOW, WHITE], count=16, speed=320, life=1.1, delay=0.12)
            effects.cue(sounds, "star3", 0.25)
    else:
        effects.shake(3 + 5 * size_of_day, 0.25)
        effects.flash(RED, 0.18)
        effects.cue(sounds, "error")

    # Then the reasons, one after another so the sounds do not pile up.
    wait = 0.0
    if result["melted"] > 0:
        wait += 0.4
        effects.drip((x, y - 8), PINK, count=min(2 + result["melted"] // 15, 12), delay=wait)
        effects.float_text(f"{result['melted']} melted", (x, y + 34), ORANGE, "small", rise=-14, life=1.8, delay=wait, plate=True)
        effects.cue(sounds, "melt", wait)
    elif result["missed"] > 0:
        wait += 0.4
        effects.float_text(f"sold out! {result['missed']} missed", (x, y + 34), YELLOW, "small", rise=-14, life=1.8, delay=wait, plate=True)
        effects.cue(sounds, "runout", wait)
    if result["shared"]:
        wait += 0.5
        effects.float_text("both trucks were here", (x, y + 62), BLUE, "small", rise=-14, life=1.8, delay=wait, plate=True)
        effects.cue(sounds, "shared", wait)
    return wait


# ---------------------------------------------------------------- self-test

def write_wav(path, samples, rate=RATE):
    """Save one sound (numbers between -1 and 1) as a 16-bit mono .wav file."""
    with wave_file.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes((samples * 32767).astype(np.int16).tobytes())


def self_test():
    """Write every sound to .studio/shots/juice/<name>.wav and print its length and loudness."""
    folder = Path(__file__).parent / ".studio" / "shots" / "juice"
    folder.mkdir(parents=True, exist_ok=True)
    problems = 0
    print(f"{'sound':<13}{'seconds':>8}{'peak':>7}{'average':>9}")
    for name, samples in make_sounds().items():
        write_wav(folder / f"{name}.wav", samples)
        peak = float(np.max(np.abs(samples)))
        average = float(np.sqrt(np.mean(samples ** 2)))     # "RMS": a fair measure of overall loudness
        ends = max(abs(samples[0]), abs(samples[-1]))       # should be near 0, or it would click
        note = ""
        if peak >= 0.99:
            note = "  CLIPS"
        elif peak < 0.02:
            note = "  SILENT"
        elif ends > 0.02:
            note = "  CLICK AT AN END"
        problems += bool(note)
        print(f"{name:<13}{len(samples) / RATE:>8.3f}{peak:>7.2f}{average:>9.3f}{note}")
    print(f"wrote the .wav files to {folder}")
    print("all sounds fine" if problems == 0 else f"{problems} sounds need fixing")


if __name__ == "__main__":
    self_test()
