"""The wildcard-comfyui style: the anime wild card with rooms, characters and a
moving opening shot made on this PC in ComfyUI, instead of drawn in code.

The artwork is kept in assets/anime and made by artwork.py. ComfyUI draws no
diagram, label or number: the topic's scenes still come from the pipeline and
play on the screen above the two characters. Each character's mouth is laid
over a clip in which nobody speaks, in the shape of the sound being spoken.

A folder of artwork holds:
    room.jpg            the still room (not in an opening)
    clip.mp4            the moving part of the picture
    clip.json           the clip's top row, and where each head is in every picture
    <who>-<shape>.png   each mouth shape of each character
"""
import json
import subprocess

import imageio_ffmpeg
import numpy as np
import skia

from . import anime, layout, lipsync, styles
from .config import ANIME_ART, FPS, H, W

HEAD_X = {"library": (328, 769), "workshop": (343, 752)}    # where each speech bubble points
CLIP_FPS = 15          # each picture lasts exactly two of the video's frames
DISSOLVE = 0.25        # seconds from the opening shot into the room
FEATHER = 40           # rows over which the moving strip blends into the still room


def speaking_at(mouths, t):
    """(who, mouth shape) at time t, from voice.build_cast_voiceover."""
    return mouths[min(int(round(t * FPS)), len(mouths) - 1)] if mouths else ("", "shut")


class Clip:
    """A moving picture whose characters' mouths can take any shape."""

    def __init__(self, folder, feather=0):
        spec = json.loads((folder / "clip.json").read_text(encoding="utf-8"))
        self.top, self.heads = spec["top"], spec["heads"]
        raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-i", str(folder / "clip.mp4"),
                              "-f", "rawvideo", "-pix_fmt", "bgra", "-"], stdout=subprocess.PIPE, check=True).stdout
        frames = np.frombuffer(raw, np.uint8).reshape(-1, H - self.top, W, 4).copy()
        if feather:
            fade = np.linspace(0, 1, feather, dtype=np.float32)[:, None, None]
            frames[:, :feather] = np.round(frames[:, :feather] * fade).astype(np.uint8)
        self._pixels = frames          # skia does not hold on to the array its images point at
        self.frames = [skia.Image.fromarray(f, colorType=skia.kBGRA_8888_ColorType,
                                            alphaType=skia.kPremul_AlphaType, copy=False) for f in frames]
        self.mouths = {(who, s): skia.Image.open(str(folder / f"{who}-{s}.png"))
                       for who in self.heads for s in lipsync.SHAPES}

    @property
    def seconds(self):
        return len(self.frames) / CLIP_FPS

    def draw(self, c, n, speaking):
        """Picture n, with `speaking` = (who, shape): that mouth takes the
        shape and every other one is shut."""
        c.drawImage(self.frames[n], 0, self.top)
        for who, head in self.heads.items():
            (a, b, x), (d, e, y) = head["places"][n]
            c.save()
            c.translate(0, self.top)
            c.concat(skia.Matrix.MakeAll(a, b, x, d, e, y, 0, 0, 1))
            c.drawImage(self.mouths[who, speaking[1] if who == speaking[0] else "shut"], *head["at"],
                        skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kNone))
            c.restore()


class Look:
    """One topic's artwork, and how it draws the room, the characters and the
    opening shot."""

    def __init__(self, topic, account):
        self.name, self.cast = styles.ROOMS[account["kind"]]
        folder = ANIME_ART / self.name
        self.still = skia.Image.open(str(folder / "room.jpg"))
        self.listening = Clip(folder, FEATHER)
        self.opening = Clip(ANIME_ART / "openings" / topic["opening"])
        self.dissolve_at = self.opening.seconds - DISSOLVE

    def room(self, c):
        c.drawImage(self.still, 0, 0)

    def cast_layer(self, c, topic, t, chunks, speaking):
        # The clip's last picture is its first, so it loops without it.
        self.listening.draw(c, int(t * CLIP_FPS) % (len(self.listening.frames) - 1), speaking)
        chunk = anime._current(chunks, t)
        if chunk:
            who = anime.speaker_of(topic, chunk[0]["beat"])
            anime._speech(c, chunk, t, HEAD_X[self.name][self.cast.index(who)])

    def open_frame(self, c, t, speaking):
        self.opening.draw(c, min(int(t * CLIP_FPS), len(self.opening.frames) - 1), speaking)

    def frame(self, c, t, mouths, end, loop_fade, over_opening, studio):
        """The whole picture at t: the opening shot, dissolving into the scenes
        in the room, and fading back to the opening's first picture at the end.

        over_opening(t) draws the title and captions over the opening shot and
        studio() the ordinary frame. Each tells the layout record how visible it
        leaves its text."""
        into = (t - self.dissolve_at) / DISSOLVE
        if into < 1:
            self.open_frame(c, t, speaking_at(mouths, t))
            with layout.faded(1 - max(0.0, into)):
                over_opening(t)
            if into > 0:
                c.saveLayerAlpha(None, int(255 * into))
                with layout.faded(into):
                    studio()
                c.restore()
            return
        back = max(0.0, (t - (end - loop_fade)) / loop_fade) if end else 0.0
        with layout.faded(1 - min(1.0, back)):
            studio()
        if back:
            c.saveLayerAlpha(None, int(round(255 * min(1.0, back))))
            self.open_frame(c, 0.0, speaking_at(mouths, 0.0))
            over_opening(None)
            c.restore()
