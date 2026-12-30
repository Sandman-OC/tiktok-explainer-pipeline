"""Cut-paper and felt pictures moved about like stop-motion: the backgrounds and
props in assets/paper and assets/felt (made by cutouts.py), and paper shapes
drawn here to match."""
import math

import skia

from .config import FELT_ART, H, PAPER_ART, W
from .draw import draw_text, ease_out, font, paint, phase, quiet, rgb, text_width

STEPS = 12          # stop-motion pictures a second for props moved by hand
_images = {}
_SMOOTH = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)
SHADOW = 26         # clear margin round a prop's shadow, in its own pixels


def by_hand(t):
    """Time held for a twelfth of a second at once, as stop-motion moves."""
    return math.floor(t * STEPS + 1e-6) / STEPS


def wobble(t, seed=0, size=0.8):
    """A small angle in degrees that changes with each stop-motion picture."""
    return size * math.sin(math.floor(t * STEPS + 1e-6) * 2.4 + seed * 1.7)


def scatter(k, salt=0.0):
    """A fixed number from 0 to 1 for the k-th of many drops or crumbs."""
    return math.sin(k * 127.1 + salt * 311.7) * 43758.5453 % 1.0


def _raster(w, h, draw):
    surf = skia.Surface.MakeRasterN32Premul(int(w), int(h))
    draw(surf.getCanvas())
    return surf.makeImageSnapshot().withDefaultMipmaps()


def picture(name):
    if name not in _images:
        path = next((folder / f"{name}{ext}" for folder in (PAPER_ART, FELT_ART) for ext in (".jpg", ".png")
                     if (folder / f"{name}{ext}").exists()), None)
        if path is None:
            raise FileNotFoundError(f"no picture \"{name}\" in {PAPER_ART} or {FELT_ART}; make it with python -m tiktok.cutouts")
        img = skia.Image.open(str(path))
        _images[name] = _raster(img.width(), img.height(), lambda c: c.drawImage(img, 0, 0))
    return _images[name]


def _shadow(name):
    key = ("shadow", name)
    if key not in _images:
        img = picture(name)

        def draw(c):
            p = skia.Paint(ColorFilter=skia.ColorFilters.Blend(skia.Color(20, 12, 30, 120), skia.BlendMode.kSrcIn),
                           ImageFilter=skia.ImageFilters.Blur(9, 9))
            c.drawImage(img, SHADOW, SHADOW, skia.SamplingOptions(), p)
        _images[key] = _raster(img.width() + 2 * SHADOW, img.height() + 2 * SHADOW, draw)
    return _images[key]


def background(c, name, t, dur, drift=26):
    """The whole-frame scene, sliding slowly sideways. It is drawn a little
    larger than the frame so that the slide shows no edge."""
    w, h = round(W + 2.4 * drift), round(H * (1 + 2.4 * drift / W))
    key = ("background", name, drift)
    if key not in _images:
        # Scaled once: resampling the whole picture took most of each frame.
        img = picture(name)
        _images[key] = _raster(w, h, lambda c: c.drawImageRect(img, skia.Rect(0, 0, w, h), _SMOOTH))
    x = -drift * 1.2 + drift * math.sin(min(1, t / max(dur, 1e-6)) * math.pi - math.pi / 2)
    c.drawImage(_images[key], x, (H - h) / 2, skia.SamplingOptions(skia.FilterMode.kLinear))


def prop(c, name, x, y, h, angle=0.0, alpha=1.0, tint=None, shadow=True):
    """A prop h pixels high centred on (x, y), over its own soft shadow.
    tint is a colour filter, such as the grey of a lead gnome."""
    if alpha <= 0 or h <= 0:
        return
    img = picture(name)
    k = h / img.height()

    def place(image, margin, dx, dy, p):
        c.save()
        c.translate(x + dx, y + dy)
        c.rotate(angle)
        c.scale(k, k)
        c.drawImage(image, -img.width() / 2 - margin, -img.height() / 2 - margin, _SMOOTH, p)
        c.restore()

    if shadow:
        # The light comes from the upper left whichever way the prop turns.
        place(_shadow(name), SHADOW, 8, 14, skia.Paint(AntiAlias=True, Alphaf=alpha))
    p = skia.Paint(AntiAlias=True, Alphaf=alpha)
    if tint:
        p.setColorFilter(tint)
    place(img, 0, 0, 0, p)


def width(name, h):
    img = picture(name)
    return img.width() * h / img.height()


def sheet(c, path, color, lift=8):
    """A piece of coloured paper cut to a path (or a rectangle), over its shadow."""
    if isinstance(path, skia.Rect):
        path = skia.Path().addRoundRect(path, 16, 16)
    if lift:
        p = paint(skia.Color(20, 12, 30, 90))
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, lift * 0.7))
        c.save()
        c.translate(lift * 0.6, lift)
        c.drawPath(path, p)
        c.restore()
    c.drawPath(path, paint(rgb(color)))


def tear(x, y, size, angle=0.0):
    """A teardrop's outline: its round end at (x, y) leads the way it falls,
    straight down at angle 0 and to the left at 90."""
    r = size / 2
    path = skia.Path()
    path.moveTo(0, -2.1 * r)
    path.cubicTo(0.35 * r, -1.2 * r, r, -0.7 * r, r, 0)
    path.arcTo(skia.Rect(-r, -r, r, r), 0, 180, False)
    path.cubicTo(-r, -0.7 * r, -0.35 * r, -1.2 * r, 0, -2.1 * r)
    path.close()
    m = skia.Matrix()
    m.setRotate(angle)
    m.postTranslate(x, y)
    path.transform(m)
    return path


CARD_TOP = 474


def card(c, t, place, line, color="#d6322f"):
    """The forecast's paper card at the top of the stage: a place and its
    weather. It drops in from above."""
    shown = phase(t, 0.05, 0.2)
    if quiet() or shown <= 0:
        return
    big, small = font("black", 50), font("bold", 36)
    w = max(text_width(place, big), text_width(line, small)) + 76
    x, y = W / 2 - 50, CARD_TOP - 60 * (1 - ease_out(phase(t, 0.05, 0.35)))
    c.saveLayerAlpha(None, int(255 * shown))
    # Only the paper tilts: level text keeps the layout check's boxes exact.
    c.save()
    c.translate(x, y + 64)
    c.rotate(-0.8)
    sheet(c, skia.Rect.MakeXYWH(-w / 2, -64, w, 128), "#fffaf0", 10)
    c.restore()
    draw_text(c, place, x, y + 58, big, rgb("#1d2233"), shadow=False)
    draw_text(c, line, x, y + 106, small, rgb(color), shadow=False)
    c.restore()
