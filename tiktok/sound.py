"""Sound under the voice: an ambient bed and short effects timed to the
motion on screen, all synthesised here from sine waves and noise. Nothing is
downloaded, so no track can draw a licence or copyright claim.

The bed is built in the frequency domain over exactly the video's length, so
its end runs straight into its start and the replay loop has no seam.
"""
import math

import numpy as np

from .config import SAMPLE_RATE as SR

# Levels as RMS of the bed on its own, and the peak of each effect, against a
# voice normalised to a 0.89 peak.
BED_UNDER_VOICE = 0.012
BED_ALONE = 0.03
PEAK_LIMIT = 0.95
DUCK_SMOOTH = 0.25        # seconds the bed takes to dip under the voice and rise again

# Low chords for each account's bed, in hertz: an open fifth with a ninth for
# space, a warmer minor-seventh voicing for the workshop.
CHORDS = {"science": [55.0, 82.41, 110.0, 164.81, 246.94],
          "mechanism": [65.41, 98.0, 116.54, 155.56, 196.0]}
# Band of the noise layer: a soft hiss for space, a duller room tone for the
# workshop.
NOISE_BAND = {"science": (300.0, 4000.0), "mechanism": (80.0, 900.0)}


def _periodic_noise(n, lo, hi, rng):
    """Noise with energy only between lo and hi Hz, falling as 1/sqrt(f).
    Shaped by FFT over the whole buffer, so it repeats seamlessly."""
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    shape = np.where((f >= lo) & (f <= hi), 1 / np.sqrt(np.maximum(f, 1.0)), 0.0)
    out = np.fft.irfft(spec * shape, n)
    return out / (np.sqrt(np.mean(out ** 2)) or 1.0)


def bed(seconds, kind, seed=1):
    """An ambient bed `seconds` long whose last sample leads into its first:
    every partial and every swell completes a whole number of cycles."""
    n = int(round(seconds * SR))
    rng = np.random.default_rng(seed)
    t = np.arange(n) / SR
    length = n / SR
    out = np.zeros(n)
    for i, f in enumerate(CHORDS[kind]):
        f = max(1, round(f * length)) / length
        # Each note swells and fades over about 6 to 11 seconds, out of step
        # with the others.
        swell_cycles = max(1, round(length / (6 + 1.3 * i)))
        swell = 0.55 + 0.45 * np.sin(2 * math.pi * swell_cycles * t / length + i * 1.7)
        out += swell * np.sin(2 * math.pi * f * t + rng.uniform(0, 2 * math.pi)) / (1 + 0.4 * i)
    out /= np.sqrt(np.mean(out ** 2)) or 1.0
    lo, hi = NOISE_BAND[kind]
    out = 0.8 * out + 0.35 * _periodic_noise(n, lo, hi, rng)
    return out / (np.sqrt(np.mean(out ** 2)) or 1.0)


# One-shot effects ---------------------------------------------------------

def _decay(seconds, tau):
    t = np.arange(int(seconds * SR)) / SR
    return t, np.exp(-t / tau)


def _band_noise(n, lo, hi, rng):
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    out = np.fft.irfft(spec * ((f >= lo) & (f <= hi)), n)
    return out / (np.max(np.abs(out)) or 1.0)


def effect(kind, rng):
    """A short sound, peak 1.0 before its level is applied."""
    if kind == "tick":          # a clock tick: a bright metallic tap
        t, env = _decay(0.06, 0.008)
        x = (np.sin(2 * math.pi * 2900 * t) + 0.6 * np.sin(2 * math.pi * 5150 * t)) * env
        x[:60] += rng.uniform(-1, 1, 60) * np.linspace(1, 0, 60)
    elif kind == "clack":       # a part dropping into place
        t, env = _decay(0.12, 0.02)
        x = (np.sin(2 * math.pi * 820 * t) + 0.7 * np.sin(2 * math.pi * 1730 * t)
             + 0.4 * np.sin(2 * math.pi * 3100 * t)) * env
        x[:150] += rng.uniform(-1, 1, 150) * np.linspace(1, 0, 150)
    elif kind == "thump":       # a low knock, such as a power stroke
        t, env = _decay(0.3, 0.06)
        f = 55 + 60 * np.exp(-t / 0.03)
        x = np.sin(2 * math.pi * np.cumsum(f) / SR) * env
    elif kind == "pop":         # something appearing
        t, env = _decay(0.08, 0.018)
        f = 900 * np.exp(-t / 0.03) + 320
        x = np.sin(2 * math.pi * np.cumsum(f) / SR) * env
    elif kind == "zip":         # one zipper tooth or a fine ratchet
        n = int(0.012 * SR)
        x = _band_noise(n, 2500, 7000, rng) * np.linspace(1, 0, n) ** 2
    elif kind == "chime":       # a number arriving on screen
        t, env = _decay(1.6, 0.45)
        x = sum(a * np.sin(2 * math.pi * f * t) * np.exp(-t / (0.45 / k))
                for k, (f, a) in enumerate(((880, 1.0), (1320, 0.5), (1760, 0.35), (2640, 0.2)), 1))
        x = x * np.minimum(1, t / 0.004)
    elif kind == "whoosh":      # a scene change
        n = int(0.7 * SR)
        x = _band_noise(n, 250, 3500, rng)
        u = np.linspace(0, 1, n)
        x = x * np.sin(math.pi * u ** 0.6) ** 2
    else:
        raise ValueError(f"unknown sound effect {kind}")
    return x / (np.max(np.abs(x)) or 1.0)


LEVEL = {"tick": 0.22, "clack": 0.3, "thump": 0.45, "pop": 0.16, "zip": 0.1,
         "chime": 0.13, "whoosh": 0.12}


def effects_track(n, events, seed=2):
    """All events [(seconds, kind)] laid into a track n samples long. An
    effect running past the end wraps round to the start, as the replay does."""
    rng = np.random.default_rng(seed)
    out = np.zeros(n)
    cache = {}
    for at, kind in sorted(events):
        if kind not in cache:
            cache[kind] = effect(kind, rng) * LEVEL[kind]
        x = cache[kind]
        i = int(round(at * SR)) % n
        idx = (np.arange(len(x)) + i) % n
        np.add.at(out, idx, x)
    return out


def envelope(voice, smooth=DUCK_SMOOTH):
    """0..1: how much the voice is speaking at each sample, smoothed."""
    win = max(1, int(smooth * SR))
    loud = (np.abs(voice) > 0.02).astype(float)
    kernel = np.ones(win) / win
    return np.clip(np.convolve(loud, kernel, mode="same") * 2, 0, 1)


def mix(voice, kind, events, seed=1):
    """Voice, ducked bed and effects in one track of the voice's length. With
    a silent voice (the loop format) the bed sits at its fuller level."""
    voice = np.asarray(voice, dtype=float)
    n = len(voice)
    b = bed(n / SR, kind, seed)
    speaking = envelope(voice)
    level = BED_ALONE + (BED_UNDER_VOICE - BED_ALONE) * speaking
    out = voice + b * level + effects_track(n, events)
    peak = float(np.max(np.abs(out))) or 1.0
    if peak > PEAK_LIMIT:
        out *= PEAK_LIMIT / peak
    return out.astype(np.float32)


def count_events(count, dur, kind, start=0.0, step=1 / 240):
    """Events wherever count(t), a whole number that rises as the scene
    moves, goes up within [0, dur). Times are start + t."""
    out, prev, t = [], None, 0.0
    while t < dur:
        k = math.floor(count(t) + 1e-9)
        if prev is not None and k > prev:
            out.append((start + t, kind))
        prev = k
        t += step
    return out
