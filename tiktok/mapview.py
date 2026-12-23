"""Animated maps from Natural Earth data (public domain), in Web Mercator.

Map units are degrees of longitude across, and Mercator-stretched degrees
down, so a camera "span" is how many degrees of longitude fill the frame."""
import json
import math
from functools import lru_cache

import skia

from .config import DATA, H, W
from .draw import clamp, draw_text, ease, font, gradient_rect, lerp, paint, phase, rgb

LAND = "#e8dcc0"
LAND_EDGE = "#8a7a5a"
SEA_TOP, SEA_BOTTOM = "#13324a", "#0b2133"
ACCENT = "#ff6b3d"
GOLD = "#ffd23f"
COLORS = {"accent": ACCENT, "gold": GOLD, "blue": "#4aa8ff", "green": "#5ccf7a",
          "red": "#e5484d", "white": "#ffffff", "grey": "#9aa4ad"}


def merc_y(lat: float) -> float:
    lat = clamp(lat, -85, 85)
    return -math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def _ring_path(path, ring):
    for i, (lon, lat) in enumerate(ring):
        x, y = lon, merc_y(lat)
        if i == 0:
            path.moveTo(x, y)
        else:
            path.lineTo(x, y)
    path.close()


def _feature_path(geom):
    path = skia.Path()
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    for poly in polys:
        for ring in poly:
            _ring_path(path, ring)
    path.setFillType(skia.PathFillType.kEvenOdd)
    return path


@lru_cache(maxsize=None)
def layer(name: str):
    """{feature name: skia.Path} for a Natural Earth layer."""
    data = json.loads((DATA / f"{name}.geojson").read_text(encoding="utf-8"))
    out = {}
    for f in data["features"]:
        props = f["properties"]
        key = props.get("ADMIN") or props.get("admin")
        if "admin_1" in name:
            key = f"{props['admin']}/{props['name']}"
        if f["geometry"] is None:
            continue
        p = _feature_path(f["geometry"])
        if key in out:
            out[key].addPath(p)
        else:
            out[key] = p
    return out


def countries():
    return layer("ne_50m_admin_0_countries")


def states():
    return layer("ne_50m_admin_1_states_provinces")


@lru_cache(maxsize=None)
def rivers():
    data = json.loads((DATA / "ne_50m_rivers_lake_centerlines.geojson").read_text(encoding="utf-8"))
    out = {}
    for f in data["features"]:
        g = f["geometry"]
        if g is None:
            continue
        lines = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
        p = out.setdefault(f["properties"].get("name") or "", skia.Path())
        for line in lines:
            for i, (lon, lat) in enumerate(line):
                (p.moveTo if i == 0 else p.lineTo)(lon, merc_y(lat))
    return out


class Camera:
    def __init__(self, lon, lat, span, cy=None):
        self.lon, self.lat, self.span = lon, lat, span
        self.k = W / span                     # pixels per map unit
        self.cy = cy if cy is not None else H * 0.44

    def xy(self, lon, lat):
        dx = (lon - self.lon + 540) % 360 - 180   # nearest copy across the 180th meridian
        return W / 2 + dx * self.k, self.cy + (merc_y(lat) - merc_y(self.lat)) * self.k

    def apply(self, c, world_offset=0):
        c.translate(W / 2, self.cy)
        c.scale(self.k, self.k)
        c.translate(-self.lon + world_offset * 360, -merc_y(self.lat))


def camera_at(keys, p):
    """Interpolate camera keyframes [{at, lon, lat, span}] at beat progress p."""
    keys = sorted(keys, key=lambda k: k.get("at", 0))
    if p <= keys[0].get("at", 0):
        k = keys[0]
        return Camera(k["lon"], k["lat"], k["span"])
    for a, b in zip(keys, keys[1:]):
        if p <= b["at"]:
            u = ease((p - a.get("at", 0)) / max(1e-6, b["at"] - a.get("at", 0)))
            dlon = (b["lon"] - a["lon"] + 540) % 360 - 180
            return Camera(a["lon"] + dlon * u, lerp(a["lat"], b["lat"], u),
                          math.exp(lerp(math.log(a["span"]), math.log(b["span"]), u)))
    k = keys[-1]
    return Camera(k["lon"], k["lat"], k["span"])


KM_PER_DEGREE = 111.32      # along the equator


def geodesic_circle(lon, lat, radius_km, n=120):
    R = 6371.0
    d = radius_km / R
    la, lo = math.radians(lat), math.radians(lon)
    pts = []
    for i in range(n + 1):
        b = math.tau * i / n
        la2 = math.asin(math.sin(la) * math.cos(d) + math.cos(la) * math.sin(d) * math.cos(b))
        lo2 = lo + math.atan2(math.sin(b) * math.sin(d) * math.cos(la),
                              math.cos(d) - math.sin(la) * math.sin(la2))
        pts.append((math.degrees(lo2), math.degrees(la2)))
    return pts


def _partial(points, frac):
    """The first `frac` of a polyline, by length in map units."""
    if frac >= 1:
        return points
    segs = [math.dist((a[0], merc_y(a[1])), (b[0], merc_y(b[1]))) for a, b in zip(points, points[1:])]
    want, out = sum(segs) * frac, [points[0]]
    for (a, b), L in zip(zip(points, points[1:]), segs):
        if want >= L:
            out.append(b)
            want -= L
        else:
            u = want / L if L else 0
            out.append((lerp(a[0], b[0], u), lerp(a[1], b[1], u)))
            break
    return out


def _densify(points, step=1.0):
    out = [points[0]]
    for a, b in zip(points, points[1:]):
        n = max(1, int(max(abs(b[0] - a[0]), abs(b[1] - a[1])) / step))
        for i in range(1, n + 1):
            out.append((lerp(a[0], b[0], i / n), lerp(a[1], b[1], i / n)))
    return out


def label(c, text, x, y, size=40, color="#ffffff", alpha=1.0, kind="bold"):
    if alpha <= 0:
        return
    draw_text(c, text, x, y, font(kind, size), rgb(color, alpha),
              outline=size * 0.18, outline_color=rgb("#0b1a26", 0.9 * alpha), shadow=False)


def map_scene(c, t, dur, spec, ctx):
    """spec: camera [{at, lon, lat, span}], highlight [{country | state,
    color, at, label?}], lines [{points [[lon, lat]...], at, dur, color,
    label?, label_at? [lon, lat], dashed?}], circles [{lon, lat, radius_km,
    at, color, label?}], points [{lon, lat, label, at, color?}], labels
    [{lon, lat, text, at, size?}], rivers [{name, at}], bodies [{body, lon,
    lat, diameter_km, at, dur?, from_lon?, from_lat?}] (a planet or moon
    drawn to the map's scale, sliding in from its from_ point).
    Every `at` and `dur` is a share of the beat (0..1)."""
    p = clamp(t / dur) if dur else 1.0
    cam = camera_at(spec["camera"], p)
    gradient_rect(c, skia.Rect(0, 0, W, H), [rgb(SEA_TOP), rgb(SEA_BOTTOM)])

    def appear(item, default_dur=0.12):
        return ease(phase(p, item.get("at", 0), item.get("dur", default_dur)))

    view = skia.Rect(-W * 0.2, -H * 0.2, W * 1.2, H * 1.2)
    for off in (-1, 0, 1):
        c.save()
        cam.apply(c, off)
        # Graticule every 10 degrees, faint, so the sea is not empty.
        g = paint(rgb("#ffffff", 0.06), stroke=1.2 / cam.k)
        for lon in range(-180, 181, 10):
            c.drawLine(lon, merc_y(-80), lon, merc_y(80), g)
        for lat in range(-80, 81, 10):
            c.drawLine(-180, merc_y(lat), 180, merc_y(lat), g)
        m = c.getTotalMatrix()
        fillp = paint(rgb(LAND))
        edge = paint(rgb(LAND_EDGE, 0.9), stroke=1.6 / cam.k)
        for name, path in countries().items():
            if not m.mapRect(path.getBounds()).intersects(view):
                continue
            c.drawPath(path, fillp)
            c.drawPath(path, edge)
        if spec.get("state_lines"):
            sl = paint(rgb(LAND_EDGE, 0.55), stroke=1.2 / cam.k)
            for key, path in states().items():
                if key.split("/")[0] in spec["state_lines"] and m.mapRect(path.getBounds()).intersects(view):
                    c.drawPath(path, sl)
        for h in spec.get("highlight", []):
            a = appear(h)
            if a <= 0:
                continue
            path = states()[h["state"]] if "state" in h else countries()[h["country"]]
            col = COLORS.get(h.get("color", "accent"), h.get("color"))
            c.drawPath(path, paint(rgb(col, 0.78 * a)))
            c.drawPath(path, paint(rgb("#ffffff", 0.9 * a), stroke=2.4 / cam.k))
        for r in spec.get("rivers", []):
            a = appear(r)
            if a > 0 and r["name"] in rivers():
                c.drawPath(rivers()[r["name"]], paint(rgb("#4aa8ff", a), stroke=4 / cam.k))
        c.restore()

    for circ in spec.get("circles", []):
        a = appear(circ, 0.15)
        if a <= 0:
            continue
        pts = geodesic_circle(circ["lon"], circ["lat"], circ["radius_km"])
        path = skia.Path()
        for i, (lo, la) in enumerate(pts):
            x, y = cam.xy(lo, la)
            (path.moveTo if i == 0 else path.lineTo)(x, y)
        col = COLORS.get(circ.get("color", "gold"))
        c.drawPath(path, paint(rgb(col, 0.18 * a)))
        pe = paint(rgb(col, a), stroke=5)
        pe.setPathEffect(skia.DashPathEffect.Make([18, 12], 0))
        c.drawPath(path, pe)

    for ln in spec.get("lines", []):
        frac = phase(p, ln.get("at", 0), ln.get("dur", 0.3))
        if frac <= 0:
            continue
        pts = _partial(_densify(ln["points"]), ease(frac))
        path = skia.Path()
        for i, (lo, la) in enumerate(pts):
            x, y = cam.xy(lo, la)
            (path.moveTo if i == 0 else path.lineTo)(x, y)
        col = COLORS.get(ln.get("color", "gold"), ln.get("color"))
        pe = paint(rgb(col), stroke=ln.get("width", 7))
        if ln.get("dashed"):
            pe.setPathEffect(skia.DashPathEffect.Make([24, 16], 0))
        c.drawPath(path, paint(rgb("#0b1a26", 0.6), stroke=ln.get("width", 7) + 6))
        c.drawPath(path, pe)
        if ln.get("label") and frac > 0.5:
            lo, la = ln.get("label_at", ln["points"][len(ln["points"]) // 2])
            x, y = cam.xy(lo, la)
            label(c, ln["label"], clamp(x, 220, W - 220), y - 22, 40, col, ease((frac - 0.5) * 2))

    for pt in spec.get("points", []):
        a = appear(pt)
        if a <= 0:
            continue
        x, y = cam.xy(pt["lon"], pt["lat"])
        col = COLORS.get(pt.get("color", "gold"), pt.get("color"))
        c.drawCircle(x, y, 13 * a + 3 * math.sin(t * 4) * a, paint(rgb(col)))
        c.drawCircle(x, y, 13 * a, paint(rgb("#0b1a26"), stroke=3))
        dy = pt.get("dy", -30)
        label(c, pt["label"], clamp(x + pt.get("dx", 0), 220, W - 220), y + dy, pt.get("size", 40), alpha=a)

    for bd in spec.get("bodies", []):
        a = appear(bd, 0.3)
        if a <= 0:
            continue
        from .bodies import draw_body
        lon = lerp(bd.get("from_lon", bd["lon"]), bd["lon"], a)
        lat = lerp(bd.get("from_lat", bd["lat"]), bd["lat"], a)
        x, y = cam.xy(lon, lat)
        # Mercator stretches lengths by 1 / cos(latitude), the same stretch
        # the land under the body has there, so the two stay to scale.
        deg = bd["diameter_km"] / (KM_PER_DEGREE * math.cos(math.radians(lat)))
        draw_body(c, bd["body"], x, y, deg * cam.k / 2, spin=t * 0.15, alpha=min(1.0, a * 3) * 0.92)

    for lb in spec.get("labels", []):
        a = appear(lb)
        x, y = cam.xy(lb["lon"], lb["lat"])
        label(c, lb["text"], x, y, lb.get("size", 46), COLORS.get(lb.get("color", "white"), "#ffffff"), a)
