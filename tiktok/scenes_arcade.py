"""Scenes of the wildcard-arcade style: the topic played as an 8-bit game. An
astronaut jumps on other worlds for Space Explainer; a coin tries to get into
a vending machine for Mechanism Explainer.

What the facts fix, and the pictures keep:
- Every jump leaves the ground at the speed of a 60 cm jump on Earth, then
  follows that world's gravity in real time. Heights share one scale.
- A rolling coin turns the way it rolls, and a beam is cut for as long as the
  coin is in it, so a wider coin cuts it for longer.
"""
import math

import skia

from .config import W
from .draw import clamp, ease, ease_out, lerp, phase
from .pixels import COLS, PX, ROWS, box, disc, dither, dots, panel, screen, sprite, text

STAGE_X = W / 2 - 50        # middle of the part TikTok's buttons leave clear
GROUND = 208                # the row the player stands on, in dots

# Space Explainer ----------------------------------------------------------

GRAVITY = {"earth": 9.8, "moon": 1.62, "jupiter": 24.79, "pluto": 0.62, "comet": 0.0}     # m/s^2
EARTH_JUMP = 0.6                                    # metres
TAKEOFF = math.sqrt(2 * GRAVITY["earth"] * EARTH_JUMP)
DOTS_PER_M = 9
CROUCH, REST = 0.35, 0.5                            # seconds before and after each jump
NERVES = 2.4                                        # and before the one off the comet

STAND = ["...WWWWW...", "..WWWWWWW..", "..WVVVVVW..", "..WVVCCVW..", "..WVVVCVW..", "..WVVVVVW..", "...WWWWW...",
         "..OOOOOOO..", ".WWWWOWWWW.", ".WWGWOWGWW.", ".WWGWWWGWW.", ".WW.WWW.WW.", ".OO.WWW.OO.", "...WWWWW...",
         "...WW.WW...", "...WW.WW...", "..OOO.OOO.."]
SQUAT = ["...WWWWW...", "..WWWWWWW..", "..WVVVVVW..", "..WVVCCVW..", "..WVVVCVW..", "..WVVVVVW..", "...WWWWW...",
         ".WOOOOOOOW.", "WWWWWOWWWWW", "WWGWWOWWGWW", "OO.WWWWW.OO", "..WWW.WWW..", "..OOO.OOO.."]
LEAP = ["OO.WWWWW.OO", "WWWWWWWWWWW", "WWWVVVVVWWW", ".WWVVCCVWW.", "..WVVVCVW..", "..WVVVVVW..", "...WWWWW...",
        "..OOOOOOO..", "..WWWOWWW..", "..WGWOWGW..", "..WGWWWGW..", "...WWWWW...", "...WWWWW...", "...WWWWW...",
        "...WW.WW...", "..WWW.WW...", "..OOO.OOO.."]


def flight_time(world):
    """How long a jump lasts there, in seconds; for ever on the comet."""
    g = GRAVITY[world]
    return 2 * TAKEOFF / g if g else math.inf


def jump_height(world, t):
    """How high the player's feet are t seconds into a jump, in metres."""
    return max(0.0, TAKEOFF * t - GRAVITY[world] * t * t / 2)


def wait(world):
    """Seconds the player stands before taking off."""
    return NERVES if world == "comet" else CROUCH


def _stars(sc, t, rows=ROWS):
    for k in range(70):
        x, y = k * 73 % COLS, k * 131 % rows
        if math.sin(t * 2 + k) > -0.8:
            box(sc, x, y, 1, 1, "W" if k % 3 else "C", 0.8)


def _sky(sc, world, t):
    if world == "earth":
        box(sc, 0, 0, COLS, ROWS, "#5fb4f2")
        for k, y in enumerate((112, 128, 98, 140)):
            x = (k * 61 + t * (3 + k)) % (COLS + 50) - 25
            for dx, dy, w in ((0, 0, 26), (4, -4, 16), (8, -7, 8)):
                box(sc, x + dx, y + dy, w, 5, "W")
        for x in range(0, COLS, 2):
            box(sc, x, GROUND - 16 - 7 * math.sin(x / 19), 2, 30, "#3c9d5a")
    elif world == "jupiter":
        for j, color in enumerate(("#c98f5a", "#e8c79a", "#b5713f", "#f0dcb8", "#d9a066", "#a85f38") * 5):
            box(sc, 0, j * 12, COLS, 12, color)
            shift = int(t * (6 if j % 2 else -5))
            for x in range(-12, COLS, 12):
                box(sc, x + shift % 12, j * 12 + 11, 7, 2, color)
    else:
        box(sc, 0, 0, COLS, ROWS, "K")
        _stars(sc, t, GROUND)
        if world == "moon":
            disc(sc, 34, 122, 9, "B")
            box(sc, 29, 118, 7, 4, "E")
            box(sc, 33, 124, 6, 3, "E")
            box(sc, 30, 115, 6, 1, "W")
        elif world == "pluto":
            disc(sc, 22, 109, 1, "Y")
            disc(sc, 36, 152, 7, "G")
        else:
            disc(sc, 30, 120, 4, "Y")


def _floor(sc, world):
    top, low = {"earth": ("E", "N"), "moon": ("#c3c7d1", "#8d93a3"), "jupiter": ("W", "G"),
                "pluto": ("#ecd9bd", "#b98d68"), "comet": ("#6b665f", "#3c3935")}[world]
    if world == "jupiter":
        # Jupiter has no ground, so the player gets a floating platform.
        box(sc, 38, GROUND, 90, 5, top)
        for x in range(38, 128, 10):
            box(sc, x, GROUND + 5, 5, 3, "R")
        return
    if world == "comet":
        # A lump a few steps across, with the dark all round it.
        for x in range(COLS):
            d = (x - 83) / 74
            if abs(d) < 1:
                y = GROUND + 46 * (1 - math.sqrt(1 - d * d)) + 1.5 * math.sin(x / 3.1) * min(1, abs(x - 83) / 12)
                box(sc, x, y, 1, 70 - 1.2 * (y - GROUND), low)
                box(sc, x, y, 1, 3, top)
        for dx, dy, r in ((-34, 22, 6), (22, 34, 9), (44, 18, 3), (-10, 48, 4)):
            disc(sc, 83 + dx, GROUND + dy, r, "#2a2725")
        return
    box(sc, 0, GROUND, COLS, ROWS - GROUND, low)
    box(sc, 0, GROUND, COLS, 4, top)
    dither(sc, 0, GROUND + 4, COLS, 6, top)
    for k in range(26):
        x, y = k * 67 % COLS, GROUND + 14 + k * 43 % 95
        box(sc, x, y, 8 + k % 5, 2, top if k % 3 == 0 else "K", 0.35)


def _tape(sc, top_m):
    """The measuring post beside the jump, one mark to the metre."""
    x = 128
    box(sc, x, GROUND - top_m * DOTS_PER_M, 2, top_m * DOTS_PER_M, "W")
    for m in range(top_m + 1):
        box(sc, x - (5 if m % 5 == 0 else 3), GROUND - m * DOTS_PER_M, 6, 1, "W")


def player(t, world):
    """(sprite, metres up) for a player who jumps, rests and jumps again."""
    t %= wait(world) + flight_time(world) + REST
    if t < wait(world):
        return (SQUAT if t > wait(world) - 0.2 else STAND), 0.0
    up = t - wait(world)
    if up < flight_time(world):
        return LEAP, jump_height(world, up)
    return (SQUAT if up - flight_time(world) < 0.15 else STAND), 0.0


def level(c, t, dur, spec, ctx):
    """One world: jumps in real time beside a post marked in metres."""
    world = spec["world"]
    pose, up = player(t, world)
    peak = TAKEOFF ** 2 / (2 * GRAVITY[world]) if GRAVITY[world] else None
    been = t > CROUCH + flight_time(world) / 2 if peak else False

    def draw(sc):
        _sky(sc, world, t)
        _floor(sc, world)
        if peak:
            _tape(sc, math.ceil(peak))
            if been:
                for x in range(66, 128, 4):
                    box(sc, x, GROUND - peak * DOTS_PER_M, 2, 1, "Y")
        if up < 3:
            box(sc, 83 - 5, GROUND, 11, 1, "K", 0.6)
        sprite(sc, pose, 83, GROUND - up * DOTS_PER_M)
        for k in range(3):
            if world == "comet" and up > 0:
                box(sc, 80 + 3 * k, GROUND - up * DOTS_PER_M + 3 + (t * 20 + 5 * k) % 14, 1, 3, "C")
    screen(c, draw)
    if peak and been:
        text(c, spec["value"], 384, min(1226, GROUND * PX - peak * DOTS_PER_M * PX + 21), 6, "Y", align="right")
    panel(c, spec["place"], spec["line"])


def start(c, t, dur, spec, ctx):
    """The game's opening screen."""
    who = spec["player"]

    def draw(sc):
        box(sc, 0, 0, COLS, ROWS, "K")
        _stars(sc, t)
        for j in range(12):         # a floor of lines running toward the player
            y = 212 + ((j + t * 2) % 12) ** 2 * 0.8
            box(sc, 0, y, COLS, 1, "P", 0.8)
        for k in range(-9, 10):
            sc.drawLine(COLS / 2 + k * 9, 212, COLS / 2 + k * 60, ROWS, dots("P", 0.6))
        box(sc, 0, 210, COLS, 2, "P")
        if who == "astronaut":
            for k, (color, r) in enumerate((("#c3c7d1", 7), ("#d9a066", 13), ("#ecd9bd", 6))):
                x, y = 34 + 50 * k, 122 + 3 * math.sin(t * 3 + k)
                disc(sc, x, y, r, color)
                if k == 1:
                    for dy in (-6, 0, 6):
                        box(sc, x - 10, y + dy, 21, 2, "#a85f38")
            hop = abs(math.sin(t * 4)) * 14
            sprite(sc, LEAP if hop > 3 else STAND, 83, 206 - hop)
        else:
            hop = abs(math.sin(t * 4)) * 22
            coin(sc, 83, 190 - hop, 14, t * 4)
    screen(c, draw)
    text(c, spec["title"], STAGE_X, 580, 8, "Y")
    if t % 0.8 < 0.55:
        text(c, "PRESS START", STAGE_X, 945 if who == "astronaut" else 720, 7, "W")


def adrift(c, t, dur, spec, ctx):
    """The joke at the end: still going, and out of coins."""
    left = max(0, 9 - int(t))

    def draw(sc):
        box(sc, 0, 0, COLS, ROWS, "K")
        _stars(sc, t)
        disc(sc, 24, 200, 3, "#6b665f")
        sc.save()
        sc.translate(83, 178)
        sc.rotate(t * 40)
        sprite(sc, LEAP, 0, 8)
        sc.restore()
    screen(c, draw)
    text(c, "GAME OVER", STAGE_X, 560, 10, "R")
    text(c, "CONTINUE?", STAGE_X, 660, 7)
    text(c, str(left), STAGE_X, 790, 14, "Y")
    if t % 0.8 < 0.55:
        text(c, "INSERT COIN", STAGE_X, 884, 6, "C")


# Mechanism Explainer --------------------------------------------------------------

SLOPE = 0.10                # how far the track drops for each dot along it
RADIUS = 11                 # the coin's, in dots
BEAM_X = (66, 108)          # where the light beams cross the track
COIL = (62, 112)            # the electromagnet's left and right ends
TRACK_Y = 176


def track(x):
    """The row of the track's top at column x."""
    return TRACK_Y + SLOPE * (x - COLS / 2)


def rolling(x, r=RADIUS):
    """How far a coin at column x has turned, in radians, clockwise."""
    return x / r


def coin(sc, x, y, r, turn, metal=("Y", "O"), hole=False, wall=None):
    """A coin seen face on. A bar across it shows how far it has turned.
    wall is what shows through a washer's hole."""
    disc(sc, x, y, r, metal[1])
    disc(sc, x, y, r - 2, metal[0])
    if hole:
        disc(sc, x, y, r // 3 + 1, metal[1])
        disc(sc, x, y, r // 3, wall or "V")
        reach = (r // 3 + 2, r - 3)
    else:
        reach = (-(r - 5), r - 5)
    for d in range(reach[0], reach[1] + 1):
        box(sc, x + d * math.cos(turn), y + d * math.sin(turn), 2, 2, metal[1])


def _inside(sc, t):
    """The machine's insides: panels, pipes and rivets."""
    box(sc, 0, 0, COLS, ROWS, "#1a1c2c")
    for j in range(0, ROWS, 32):
        for i in range(-32, COLS + 32, 48):
            x = i + (j // 32 % 2) * 24
            box(sc, x, j, 46, 30, "#232842")
            for dx, dy in ((2, 2), (42, 2), (2, 26), (42, 26)):
                box(sc, x + dx, j + dy, 1, 1, "D")


def _rail(sc, x0=0, x1=COLS):
    for x in range(int(x0), int(x1)):
        y = track(x)
        box(sc, x, y, 1, 4, "G")
        box(sc, x, y, 1, 1, "W")
        if x % 12 < 2:
            box(sc, x, y + 4, 1, 5, "D")


def across(t, dur, start_at=-14, end=COLS + 14):
    """The coin's column, crossing the frame once during the beat."""
    return lerp(start_at, end, clamp(t / dur))


def _roll(sc, x, r=RADIUS, **kind):
    coin(sc, x, track(x) - r - 1, r, rolling(x, r), **kind)


def slot(c, t, dur, spec, ctx):
    """Into the slot, down the drop and off along the track."""
    fall = 0.7

    def draw(sc):
        _inside(sc, t)
        box(sc, 14, 108, 34, 10, "G")
        box(sc, 17, 111, 28, 4, "K")
        box(sc, 17, 118, 2, track(17) - 130, "D")
        _rail(sc, 10)
        # The prize, behind its glass.
        box(sc, 118, 108, 48, 40, "V")
        chocolate(sc, 142, 138 + round(math.sin(t * 5)))
        if t < fall:
            coin(sc, 31, lerp(102, track(31) - RADIUS - 1, (t / fall) ** 2), RADIUS, rolling(31))
        else:
            _roll(sc, lerp(31, COLS - 22, clamp((t - fall) / (dur - fall))))
        box(sc, 14, 88, 34, 21, "#232842")
        box(sc, 14, 108, 34, 3, "G")
    screen(c, draw)
    panel(c, spec["place"], spec["line"])


def chocolate(sc, x, y, tilt=0.0):
    sc.save()
    sc.translate(x, y)
    sc.rotate(tilt)
    box(sc, -8, -13, 16, 26, "N")
    box(sc, -8, -13, 16, 5, "#c78b4e")
    for j in range(3):
        for i in range(2):
            box(sc, -6 + 7 * i, -6 + 6 * j, 5, 4, "#9a6233")
    box(sc, -8, 4, 16, 9, "R")
    box(sc, -6, 7, 12, 2, "W")
    sc.restore()


def cut(x, beam, r=RADIUS):
    """Whether a coin at column x stands in the beam at column `beam`."""
    return abs(x - beam) <= r


def beams(c, t, dur, spec, ctx):
    """Light beams across the track. Each is dark for as long as the coin is
    in it, which gives the coin's width."""
    x = across(t, dur)
    seen = clamp((x - (BEAM_X[0] - RADIUS)) / (2 * RADIUS))

    def draw(sc):
        _inside(sc, t)
        _rail(sc)
        for b in BEAM_X:
            box(sc, b - 4, 120, 9, 7, "G")
            box(sc, b - 2, 126, 5, 2, "R")
            low = track(b)
            stop = low
            if cut(x, b):
                stop = track(x) - RADIUS - 1 - math.sqrt(max(0, RADIUS ** 2 - (x - b) ** 2))
            box(sc, b, 128, 1, stop - 128, "R")
            box(sc, b - 1, 128, 3, stop - 128, "R", 0.35)
            box(sc, b - 4, low + 5, 9, 6, "K" if cut(x, b) else "Y")
        _roll(sc, x)
        box(sc, 40, 112, 62, 6, "K")
        box(sc, 41, 113, 60 * seen * 0.6, 4, "E")
        box(sc, 41 + 36, 111, 1, 8, "W")
    screen(c, draw)
    text(c, "WIDTH", 60, 706, 5, "W", align="left")
    text(c, "LIGHT SENSORS", STAGE_X, 1226, 5, "Y")
    panel(c, spec["place"], spec["line"])


def pattern(metal, u):
    """An example reading as a coin goes by, for u from 0 to 1."""
    bump = math.sin(math.pi * clamp(u)) ** 2
    if metal == "copper":
        return 0.95 * bump
    if metal == "steel":
        return 0.55 * bump * (1 + 0.8 * math.cos(6 * math.pi * u))
    return 0.62 * math.sin(math.pi * clamp(u)) ** 0.7 * (1 - 0.35 * math.exp(-((u - 0.5) / 0.12) ** 2))


def _trace(sc, x, y, w, h, metal, upto, color):
    box(sc, x, y - h, w, h, "K")
    box(sc, x, y - 1, w, 1, "D")
    last = None
    for i in range(int(w * clamp(upto))):
        row = round(pattern(metal, i / w) * (h - 4))
        for r in range(min(row, last if last is not None else row), max(row, last or 0) + 1):
            box(sc, x + i, y - 2 - r, 1, 1, color)
        last = row


def _coil(sc, t, x0=COIL[0], x1=COIL[1]):
    """An electromagnet over and under the track, its field pulsing."""
    for k in range(3):
        grow = (t * 14 + 6 * k) % 18
        box(sc, x0 - 4, 128 + grow, x1 - x0 + 8, 1, "C", 0.7 * (1 - grow / 18))
    for y in (118, track(COLS / 2) + 7):
        box(sc, x0 - 3, y - 1, x1 - x0 + 6, 9, "D")
        for x in range(int(x0), int(x1), 5):
            box(sc, x, y, 3, 7, "O")
            box(sc, x, y, 1, 7, "Y")


def magnet(c, t, dur, spec, ctx):
    """The coin in the magnet's field, with currents running round inside it."""
    x = lerp(-14, COLS / 2, ease_out(clamp(t / (dur * 0.35))))
    if t > dur * 0.8:
        x = lerp(COLS / 2, COLS + 14, ease(phase(t, dur * 0.8, dur * 0.2)))
    near = clamp(1 - abs(x - COLS / 2) / 30)

    def draw(sc):
        _inside(sc, t)
        _rail(sc)
        _coil(sc, t)
        _roll(sc, x)
        y = track(x) - RADIUS - 1
        for k in range(12 if near > 0.2 else 0):
            a = t * 9 + k * math.pi / 6
            r = 5 if k % 2 else 9
            box(sc, x + r * math.cos(a), y + r * math.sin(a), 2, 2, "C" if k % 3 else "W")
    screen(c, draw)
    text(c, "ELECTROMAGNET", STAGE_X, 1238, 5, "O")
    if near > 0.6:
        text(c, "CURRENTS", 640, 930, 5, "C", align="left")
    panel(c, spec["place"], spec["line"])


METALS = (("copper", ("#e2894f", "#9c4f24")), ("steel", ("#d5dbe6", "#7d869c")), ("brass", ("Y", "O")))


def signatures(c, t, dur, spec, ctx):
    """Three metals, three different patterns."""
    def draw(sc):
        _inside(sc, t)
        for k, (name, metal) in enumerate(METALS):
            y = 128 + 30 * k
            coin(sc, 28, y - 10, 9, t * 1.5, metal)
            _trace(sc, 46, y, 100, 22, name, phase(t, 0.3 + 0.35 * k, dur * 0.45), metal[0])
    screen(c, draw)
    text(c, "example patterns", STAGE_X, 1206, 5, "G")
    panel(c, spec["place"], spec["line"])


def boss(c, t, dur, spec, ctx):
    """The computer checks the readings against its list of real coins."""
    found = t > dur * 0.72
    at = 2 if found else int(t * 5) % 4

    def draw(sc):
        _inside(sc, t)
        box(sc, 18, 104, 130, 92, "G")
        box(sc, 22, 108, 122, 84, "K")
        coin(sc, 46, 136, 13, 0.4)
        _trace(sc, 28, 180, 38, 20, "brass", 1, "Y")
        box(sc, 72, 112, 1, 76, "D")
        for k, (r, metal) in enumerate(((6, METALS[0][1]), (8, METALS[1][1]), (8, METALS[2][1]), (6, METALS[1][1]))):
            y = 121 + 19 * k
            if k == at:
                box(sc, 76, y - 9, 64, 18, "E" if found else "B")
            coin(sc, 88, y, r, 0.4, metal)
            _trace(sc, 102, y + 7, 34, 14, METALS[min(k, 2) if k < 3 else 1][0], 1, metal[0])
        for x in (30, 136):
            box(sc, x, 196, 6, 6, "D")
    screen(c, draw)
    text(c, "MATCH!" if found else "YOU", 276, 704, 5, "E" if found else "W")
    panel(c, spec["place"], spec["line"])


GATE = 122                  # where the reject gate opens
TRAY = 205                  # the bottom of the reject tray


def reject(c, t, dur, spec, ctx):
    """A washer: the right width, the wrong metal, and out."""
    x = across(t, dur * 0.62, -14, GATE)
    drop = phase(t, dur * 0.62, 0.9)
    wide, wrong = x > 44, x > 90

    def draw(sc):
        _inside(sc, t)
        _rail(sc, 0, GATE - 12 if drop > 0 else COLS)
        if drop > 0:
            _rail(sc, GATE + 13)
            for j in range(22):
                box(sc, GATE - 12 + j * 0.3, track(GATE - 12) + j, 2, 1, "R")
        for b in (32, 34):
            box(sc, b, 128, 1, track(b) - 128, "R", 0.0 if cut(x, b) else 0.9)
        box(sc, 28, 120, 10, 7, "G")
        _coil(sc, t, 66, 96)
        steel = dict(metal=("#b9c0cf", "#6d7488"), hole=True, wall="#232842")
        if drop > 0:
            y = min(TRAY - RADIUS - 1, track(GATE) - RADIUS - 1 + 90 * drop ** 2)
            coin(sc, GATE + 1, y, RADIUS, rolling(GATE), **steel)
            box(sc, GATE - 17, TRAY - 10, 36, 12, "R")
            box(sc, GATE - 17, TRAY - 10, 36, 2, "W")
        else:
            _roll(sc, x, **steel)
    screen(c, draw)
    if wide:
        text(c, "WIDTH OK", 90, 690, 5, "E", align="left")
    if wrong:
        text(c, "METAL NO", 470, 690, 5, "R", align="left")
    panel(c, spec["place"], spec["line"])


def _window(sc, t):
    """The front of the machine: a shelf of snacks behind glass."""
    box(sc, 0, 0, COLS, ROWS, "#8f1d2f")
    box(sc, 12, 105, 146, 105, "K")
    box(sc, 14, 107, 142, 101, "V")
    for k, color in enumerate(("E", "B", "P")):
        box(sc, 22 + 44 * k, 110, 14, 14, color)
        box(sc, 22 + 44 * k, 115, 14, 4, "W")
    box(sc, 14, 124, 142, 3, "G")


def _spiral(sc, x, y, turn):
    for k in range(4):
        box(sc, x - 10 + 6 * k + turn % 1 * 6, y - 3, 2, 8, "G")


def win(c, t, dur, spec, ctx):
    """The prize comes down."""
    drop = ease(phase(t, dur * 0.3, 0.9))

    def draw(sc):
        _window(sc, t)
        box(sc, 14, 152, 142, 3, "G")
        chocolate(sc, 84, 139 + 52 * drop if drop else 139 + round(math.sin(t * 8)))
        _spiral(sc, 84, 149, t * 2 if drop < 0.05 else 0)
        for k in range(18 if drop >= 1 else 0):
            a, r = k * 2.4, (t * 40 + k * 7) % 46
            box(sc, 84 + r * math.cos(a), 180 + r * math.sin(a) * 0.7, 2, 2, "YECOR"[k % 5])
    screen(c, draw)
    panel(c, spec["place"], spec["line"], "E")


def stuck(c, t, dur, spec, ctx):
    """The joke at the end: it has jammed on the way down."""
    shake = 2 * math.sin(t * 40) if t % 1.3 < 0.35 else 0

    def draw(sc):
        sc.save()
        sc.translate(round(shake), 0)
        _window(sc, t)
        box(sc, 14, 152, 142, 3, "G")
        chocolate(sc, 92, 164, 38 + shake)
        _spiral(sc, 84, 149, 0)
        for k in range(3):
            box(sc, 120 + 5 * k, 150 + 9 * k, 8, 1, "W", 0.7 if t % 1.3 < 0.35 else 0)
        sc.restore()
    screen(c, draw)
    if t % 0.9 < 0.6 and t > 1:
        text(c, "FINAL BOSS", STAGE_X, 1238, 8, "R")
    panel(c, spec["place"], spec["line"], "R")


SCIENCE = {"arcade_start": start, "arcade_level": level, "arcade_adrift": adrift}
MECHANISM = {"arcade_start": start, "arcade_slot": slot, "arcade_beams": beams, "arcade_magnet": magnet,
             "arcade_signatures": signatures, "arcade_boss": boss, "arcade_reject": reject, "arcade_win": win,
             "arcade_stuck": stuck}
SCENES = {**SCIENCE, **MECHANISM}


def _jumps(spec, dur):
    out, step = [], wait(spec["world"]) + flight_time(spec["world"]) + REST
    at = wait(spec["world"])
    while at < dur:
        out.append((at, "jump"))
        if at + flight_time(spec["world"]) < dur:
            out.append((at + flight_time(spec["world"]), "blip"))
        at += step
    return out


SOUNDS = {
    "arcade_start": lambda spec, dur: [(0.0, "coin")],
    "arcade_level": _jumps,
    "arcade_adrift": lambda spec, dur: [(0.1, "gameover"), *((float(k), "blip") for k in range(2, int(dur) + 1))],
    "arcade_slot": lambda spec, dur: [(0.1, "coin"), (0.7, "clack")],
    "arcade_beams": lambda spec, dur: [(dur * (b - RADIUS + 14) / (COLS + 28), "blip") for b in BEAM_X],
    "arcade_magnet": lambda spec, dur: [(dur * 0.3, "zap")],
    "arcade_signatures": lambda spec, dur: [(0.3 + 0.35 * k, "blip") for k in range(3)],
    "arcade_boss": lambda spec, dur: [*((0.2 * k, "tick") for k in range(int(dur * 0.72 / 0.2))), (dur * 0.72, "coin")],
    "arcade_reject": lambda spec, dur: [(dur * 0.24, "blip"), (dur * 0.47, "gameover"), (dur * 0.62 + 0.8, "clack")],
    "arcade_win": lambda spec, dur: [(dur * 0.3 + 0.9, "win")],
    "arcade_stuck": lambda spec, dur: [(0.0, "gameover"), *((1.3 * k, "thump") for k in range(1, int(dur / 1.3) + 1))],
}
