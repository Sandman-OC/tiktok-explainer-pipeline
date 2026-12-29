"""3D planets for the 3d-planets style: each body is rendered once in
Blender (tiktok/blender/planet.py) as a lit ball wearing its real surface
map, through one whole spin, and the 2D scenes draw those pictures in
place of the flat textured disc. Every science scene gets the 3D look
without a scene of its own, and stays to scale.

The frames are cached in cache/3d/planet-<hash>/; the hash covers the
script, the map file and every setting. A body is rendered the first time
a scene draws it, or ahead of the video by prepare().
"""
import hashlib
import json
import math
import subprocess
from collections import OrderedDict

from . import gamehold, imagery
from .config import CACHE
from .cutaway3d import BLENDER, SCRIPTS

STEPS = 360          # pictures in one turn: one per degree
SIZE = 512           # pixels across; imagery.sphere stops at the same size
ATMOSPHERE = {"earth": (0.35, 0.6, 1.0), "venus": (1.0, 0.85, 0.55),
              "uranus": (0.6, 0.95, 1.0), "neptune": (0.4, 0.6, 1.0)}

_enabled = False


def enable(on=True):
    """Draw bodies as 3D planets from now on (make and preview set this
    from the topic's style)."""
    global _enabled
    _enabled = bool(on)


def enabled():
    return _enabled


def has(body):
    return body in imagery.ASSETS and body not in ("milky-way", "crab-webb") \
        and imagery.available(body)


def _params(body):
    return {"body": body, "texture": str(imagery.path(body)), "steps": STEPS, "size": SIZE,
            "emissive": body == "sun", "atmosphere": ATMOSPHERE.get(body)}


def folder(body):
    p = _params(body)
    script = SCRIPTS / "planet.py"
    h = hashlib.sha256(json.dumps(p, sort_keys=True).encode() + script.read_bytes())
    h.update(imagery.path(body).read_bytes())
    return CACHE / "3d" / f"planet-{body}-{h.hexdigest()[:12]}", p, script


def ensure(body):
    out, p, script = folder(body)
    if (out / "done.json").exists():
        return out
    if not BLENDER.exists():
        raise FileNotFoundError(f"{BLENDER} is missing; run sh setup.sh")
    gamehold.wait_while_playing(f"Blender render of {body}")
    out.mkdir(parents=True, exist_ok=True)
    params = out / "params.json"
    params.write_text(json.dumps({**p, "out": str(out)}), encoding="utf-8")
    proc = subprocess.run([str(BLENDER), "-b", "--factory-startup", "-P", str(script), "--",
                           str(params)], capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    if proc.returncode != 0 or not (out / "done.json").exists():
        raise RuntimeError(f"Blender failed for {body}:\n{proc.stdout[-2000:]}{proc.stderr[-2000:]}")
    return out


def prepare(topic, account):
    """Render every body the topic names before its frames are drawn."""
    for name in imagery.used(topic, account):
        if has(name):
            ensure(name)


_folders = {}
_pictures = OrderedDict()


def picture(body, spin=0.0):
    """The body turned by `spin` radians, as a skia image SIZE pixels across."""
    import skia
    k = int(round((spin % math.tau) / math.tau * STEPS)) % STEPS
    key = (body, k)
    img = _pictures.get(key)
    if img is not None:
        _pictures.move_to_end(key)
        return img
    if body not in _folders:
        _folders[body] = ensure(body)
    img = skia.Image.open(str(_folders[body] / f"spin_{k:04d}.png"))
    _pictures[key] = img
    # A scene shows a few bodies turning slowly, so a short history is enough.
    if len(_pictures) > 64:
        _pictures.popitem(last=False)
    return img
