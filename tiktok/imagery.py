"""Real imagery for the space account: planet maps wrapped onto the drawn
bodies, and the Milky Way behind every scene.

Every file is free to use with credit. The licence and credit of each are
listed here; any video showing one names it on screen (CC BY 4.0 asks for
that), and its AI-label record lists it as real imagery, not AI-made.

    python -m tiktok.imagery --fetch     # download the files to data/imagery/
"""
import argparse
import math
import sys
from collections import OrderedDict

import numpy as np

from .config import DATA

FOLDER = DATA / "imagery"

SSS = "https://www.solarsystemscope.com/textures/download/"
SSS_CREDIT = ("Solar System Scope", "CC BY 4.0", "https://www.solarsystemscope.com/textures/")
NASA_SVS_CREDIT = ("NASA's Scientific Visualization Studio", "public domain",
                   "https://svs.gsfc.nasa.gov/4720")

WEBB_CRAB_CREDIT = ("NASA, ESA, CSA, STScI, T. Temim (Princeton University)", "CC BY 4.0",
                    "https://esawebb.org/images/weic2326a/")

# name: (file, download address, (credit, licence, page))
ASSETS = {
    "milky-way": ("8k_stars_milky_way.jpg", SSS + "8k_stars_milky_way.jpg", SSS_CREDIT),
    "sun": ("2k_sun.jpg", SSS + "2k_sun.jpg", SSS_CREDIT),
    "mercury": ("2k_mercury.jpg", SSS + "2k_mercury.jpg", SSS_CREDIT),
    "venus": ("2k_venus_atmosphere.jpg", SSS + "2k_venus_atmosphere.jpg", SSS_CREDIT),
    "earth": ("2k_earth_daymap.jpg", SSS + "2k_earth_daymap.jpg", SSS_CREDIT),
    "moon": ("lroc_color_2k.jpg",
             "https://svs.gsfc.nasa.gov/vis/a000000/a004700/a004720/lroc_color_2k.jpg",
             NASA_SVS_CREDIT),
    "mars": ("2k_mars.jpg", SSS + "2k_mars.jpg", SSS_CREDIT),
    "jupiter": ("2k_jupiter.jpg", SSS + "2k_jupiter.jpg", SSS_CREDIT),
    "saturn": ("2k_saturn.jpg", SSS + "2k_saturn.jpg", SSS_CREDIT),
    "uranus": ("2k_uranus.jpg", SSS + "2k_uranus.jpg", SSS_CREDIT),
    "neptune": ("2k_neptune.jpg", SSS + "2k_neptune.jpg", SSS_CREDIT),
    "crab-webb": ("weic2326a.jpg", "https://cdn.esawebb.org/archives/images/screen/weic2326a.jpg",
                  WEBB_CRAB_CREDIT),
}
# Solar System Scope's firewall closes the connection on agents that call
# themselves "compatible" bots, so the downloads name the project plainly.
USER_AGENT = "explainer-pipeline/1.0"

_enabled = False


def enable(on=True):
    """Switch real imagery on for the bodies drawn from now on."""
    global _enabled
    _enabled = bool(on)


def enabled():
    return _enabled


def path(name):
    return FOLDER / ASSETS[name][0]


def available(name):
    return name in ASSETS and path(name).exists()


def used(topic, account):
    """The imagery a topic's video shows: the backdrop, and every body named
    anywhere in its scenes."""
    from . import styles        # styles reads the scene modules, which draw with this one
    if not styles.shows_imagery(topic, account):
        return []
    names = {"milky-way"}

    def walk(obj):
        if isinstance(obj, str):
            if obj in ASSETS:
                names.add(obj)
        elif isinstance(obj, dict):
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list):
            for v in obj:
                walk(v)
    for b in topic["beats"]:
        walk(b.get("visual", {}))
    return sorted(n for n in names if n in ASSETS)


def credit(topic, account):
    """One line naming each source of imagery and its licence, or ''."""
    seen = OrderedDict()
    for n in used(topic, account):
        who, licence, _ = ASSETS[n][2]
        seen[who] = licence
    parts = [f"{who} ({lic})" if lic != "public domain" else who for who, lic in seen.items()]
    return ", ".join(parts)


def records(topic, account):
    """What the AI-label record says about the imagery."""
    return [{"name": n, "file": ASSETS[n][0], "credit": ASSETS[n][2][0],
             "licence": ASSETS[n][2][1], "page": ASSETS[n][2][2]}
            for n in used(topic, account)]


# Textures ---------------------------------------------------------------

_maps = {}


def _texture(name):
    if name not in _maps:
        from PIL import Image
        with Image.open(path(name)) as img:
            _maps[name] = np.asarray(img.convert("RGB"))
    return _maps[name]


_grids = {}


def _grid(size):
    """Per pixel of a size x size disc: longitude and latitude seen from the
    front, a mask for the disc, and a soft limb darkening."""
    if size not in _grids:
        u = (np.arange(size) + 0.5) / size * 2 - 1
        x, y = np.meshgrid(u, u)
        rr = x * x + y * y
        inside = rr <= 1.0
        z = np.sqrt(np.clip(1 - rr, 0, 1))
        lon = np.arctan2(x, z)
        lat = np.arcsin(np.clip(-y, -1, 1))
        limb = 0.55 + 0.45 * z ** 0.6
        _grids[size] = (lon, lat, inside, limb)
    return _grids[size]


_spheres = OrderedDict()
SPIN_STEPS = 1440          # a turn is cut into this many cached positions


def sphere(name, r, spin=0.0):
    """A skia image of the body's map wrapped onto a ball seen from the
    front, turned by `spin` radians, about 2r pixels across."""
    import skia
    size = int(min(512, max(16, 2 ** math.ceil(math.log2(max(2 * r, 1))))))
    step = int(round((spin % math.tau) / math.tau * SPIN_STEPS)) % SPIN_STEPS
    key = (name, size, step)
    img = _spheres.get(key)
    if img is not None:
        _spheres.move_to_end(key)
        return img
    tex = _texture(name)
    th, tw = tex.shape[:2]
    lon, lat, inside, limb = _grid(size)
    a = lon + step / SPIN_STEPS * math.tau
    col = ((a / math.tau + 0.5) % 1.0 * (tw - 1)).astype(np.int32)
    row = ((0.5 - lat / math.pi) * (th - 1)).astype(np.int32)
    rgb = tex[row, col].astype(np.float32) * limb[..., None]
    out = np.zeros((size, size, 4), np.uint8)
    # skia's native byte order here is BGRA (see render._surface).
    out[..., 0] = rgb[..., 2]
    out[..., 1] = rgb[..., 1]
    out[..., 2] = rgb[..., 0]
    out[..., 3] = 255
    out[~inside] = 0
    img = skia.Image.fromarray(out, colorType=skia.kBGRA_8888_ColorType)
    _spheres[key] = img
    if len(_spheres) > 256:
        _spheres.popitem(last=False)
    return img


_backdrop = {}
BACKDROP_ALPHA = 0.6
BACKDROP_DRIFT = 6.0        # pixels a second the sky slides to the left


def draw_backdrop(c, t, name="milky-way"):
    """The Milky Way photograph behind a scene, slightly dimmed, drifting
    slowly sideways."""
    import skia
    from .config import H, W
    if not available(name):
        raise FileNotFoundError(f"{path(name)} is missing; run python -m tiktok.imagery --fetch")
    if name not in _backdrop:
        _backdrop[name] = skia.Image.open(str(path(name)))
    img = _backdrop[name]
    iw, ih = img.width(), img.height()
    # A window of the panorama as tall as its middle band, as wide as the
    # frame's shape needs.
    src_h = ih * 0.5
    src_w = src_h * W / H
    x0 = (iw * 0.35 + t * BACKDROP_DRIFT) % (iw - src_w)
    p = skia.Paint(AntiAlias=True)
    p.setAlphaf(BACKDROP_ALPHA)
    c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Color=skia.Color(3, 5, 12)))
    c.drawImageRect(img, skia.Rect(x0, ih * 0.25, x0 + src_w, ih * 0.25 + src_h),
                    skia.Rect(0, 0, W, H), skia.SamplingOptions(skia.FilterMode.kLinear), p)


_photos = {}


def draw_photo(c, name, rect, alpha=1.0):
    """A photograph scaled to cover `rect`, cropped to its middle."""
    import skia
    if name not in _photos:
        _photos[name] = skia.Image.open(str(path(name)))
    img = _photos[name]
    iw, ih = img.width(), img.height()
    scale = max(rect.width() / iw, rect.height() / ih)
    sw, sh = rect.width() / scale, rect.height() / scale
    src = skia.Rect((iw - sw) / 2, (ih - sh) / 2, (iw + sw) / 2, (ih + sh) / 2)
    p = skia.Paint(AntiAlias=True)
    p.setAlphaf(alpha)
    c.drawImageRect(img, src, rect, skia.SamplingOptions(skia.FilterMode.kLinear), p)


def fetch_all():
    from .net import get
    FOLDER.mkdir(parents=True, exist_ok=True)
    for name, (file, url, _) in ASSETS.items():
        dest = FOLDER / file
        if dest.exists() and dest.stat().st_size:
            continue
        body, ctype = get(url, USER_AGENT)
        if not ctype.startswith("image/"):
            raise OSError(f"{url} sent {ctype}, not an image")
        dest.write_bytes(body)
        print(f"{name}: {len(body):,} bytes")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fetch", action="store_true", help="download every image to data/imagery/")
    args = ap.parse_args(argv)
    if args.fetch:
        fetch_all()
    return 0


if __name__ == "__main__":
    sys.exit(main())
