"""3D cutaways for the mechanism account, rendered by Blender.

A beat whose visual is {"type": "cutaway3d", "model": "lock", ...} shows a
Blender model with a slow camera push-in, in the look the topic's style
names (studio or low-poly, tiktok/blender/looks.py). Blender renders
the beat's frames once, headless, into cache/3d/<hash>/; the hash covers the
model's script and every setting, so a change re-renders and nothing else
does, and the two looks cache apart. Blender also writes where each part sits on screen in every frame, and
the labels are drawn over the picture in 2D, appearing part by part.

spec: model (a script in tiktok/blender/, such as "lock"), push ([camera
distance at the start, at the end]), tilt_deg, labels (parts to name, in the
order they appear), highlight (one part in the accent colour), caption, and
the model's own motion settings, which pass to its script unchanged (the
lock's key, insert and turn).
"""
import hashlib
import json
import math
import subprocess
from pathlib import Path

from . import gamehold
from .config import CACHE, FPS, H, ROOT, W

BLENDER = ROOT / "tools" / "blender-5.3.1-windows-x64" / "blender.exe"
SCRIPTS = Path(__file__).resolve().parent / "blender"
# Where each label sits relative to its part, in pixels, so the text clears
# the model; and the gap between one label appearing and the next.
OFFSETS = {"plug": (-200, 220), "housing": (-120, -200), "pins": (-260, -150),
           "key pins": (-260, 180), "driver pins": (-250, -170), "springs": (220, -170),
           "shear line": (-60, -260), "key": (60, 240)}
LABEL_STEP = 1.2


def _params(spec, frames, look):
    own = {k: v for k, v in spec.items() if k not in ("type", "labels", "caption")}
    return {"push": [15.0, 12.0], "tilt_deg": 22, **own, "look": look, "frames": frames,
            "fps": FPS, "width": W, "height": H}


def folder(spec, dur, look="studio"):
    frames = max(1, int(math.ceil(dur * FPS)))
    p = _params(spec, frames, look)
    script = SCRIPTS / f"{p['model']}.py"
    # The shared looks module is part of every model's render, and the kit is
    # part of every model built on it.
    code = script.read_bytes() + (SCRIPTS / "looks.py").read_bytes()
    if b"import kit" in code:
        code += (SCRIPTS / "kit.py").read_bytes()
    key = hashlib.sha256(json.dumps(p, sort_keys=True).encode() + code).hexdigest()
    return CACHE / "3d" / key[:16], p, script


def ensure(spec, dur, look="studio"):
    """Render the beat's frames unless the cache already holds them all."""
    out, p, script = folder(spec, dur, look)
    if (out / "anchors.json").exists():
        return out
    if not BLENDER.exists():
        raise FileNotFoundError(f"{BLENDER} is missing; run sh setup.sh")
    gamehold.wait_while_playing(f"Blender render of {script.stem}")
    out.mkdir(parents=True, exist_ok=True)
    params = out / "params.json"
    params.write_text(json.dumps({**p, "out": str(out)}), encoding="utf-8")
    proc = subprocess.run([str(BLENDER), "-b", "--factory-startup", "-P", str(script), "--",
                           str(params)], capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    if proc.returncode != 0 or not (out / "anchors.json").exists():
        raise RuntimeError(f"Blender failed for {script.name}:\n{proc.stdout[-2000:]}{proc.stderr[-2000:]}")
    return out


def prepare(beats, timing, look="studio"):
    """Render every 3D beat of a topic before its frames are drawn."""
    for i, (s0, s1, o) in enumerate(timing):
        spec = beats[o]["visual"]
        if o == i and spec.get("type") == "cutaway3d":
            ensure(spec, s1 - s0, look)


_frames = {}
_anchors = {}
_offsets = {}


def offsets(out):
    """Where each label sits from its part. A model built on the kit writes
    its own; the lock keeps the table above."""
    if out not in _offsets:
        own = out / "offsets.json"
        _offsets[out] = {**OFFSETS, **(json.loads(own.read_text(encoding="utf-8"))
                                       if own.exists() else {})}
    return _offsets[out]


def sounds(spec, dur):
    """The model's own sound events, recorded by Blender as it moved the
    parts, from whichever look was rendered (the motion is the same in both).
    A model without a record, such as the lock, keeps the drive's clacks."""
    from .scenes_mechanism import _geneva_sounds
    for look in ("studio", "lowpoly"):
        own = folder(spec, dur, look)[0] / "sounds.json"
        if own.exists():
            return [tuple(e) for e in json.loads(own.read_text(encoding="utf-8"))]
    return _geneva_sounds(spec, dur)


def cutaway3d(c, t, dur, spec, ctx):
    import skia

    from .draw import ease, phase
    from .scenes_mechanism import _caption, _tag
    out = ensure(spec, dur, ctx.get("look", "studio"))
    if out not in _anchors:
        _anchors[out] = json.loads((out / "anchors.json").read_text(encoding="utf-8"))
    k = min(len(_anchors[out]) - 1, max(0, int(t * FPS)))
    key = (out, k)
    img = _frames.get(key)
    if img is None:
        # Frames are drawn in order, so only the current one is kept.
        img = skia.Image.open(str(out / f"frame_{k + 1:04d}.png"))
        _frames.clear()
        _frames[key] = img
    c.drawImageRect(img, skia.Rect(0, 0, W, H), skia.SamplingOptions(skia.FilterMode.kLinear))
    at = _anchors[out][k]
    for j, part in enumerate(spec.get("labels", [])):
        if at[part] is None:
            continue
        x, y = at[part]
        dx, dy = offsets(out).get(part, (200, -120))
        _tag(c, part, x, y, x + dx, y + dy, ease(phase(t, 0.4 + j * LABEL_STEP, 0.5)))
    _caption(c, spec, t)
