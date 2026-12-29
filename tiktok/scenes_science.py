"""Animated diagrams for the science account. Sizes and distances are drawn
to scale from the numbers in each topic file.

Every scene is a function (canvas, t, dur, spec, ctx): t is seconds into the
beat, dur the beat's length, spec the beat's "visual" object."""
import math

import skia

from .bodies import draw_body
from .config import H, SAFE_LEFT, SAFE_RIGHT, STAGE_BOTTOM, STAGE_TOP, W
from .draw import (Room, clamp, ease, ease_out, gradient_rect, lerp, paint, phase, rgb)
from .sound import count_events
from .draw import keep_inside as _inside
from .draw import label as _label

MID_Y = (STAGE_TOP + STAGE_BOTTOM) / 2
ACCENT = "#ffd23f"
DOT = 6        # radius in pixels at or below which a body is a dot
SMALL = 80     # radius in pixels below which a body's name may sit above it


def compare(c, t, dur, spec, ctx):
    """Bodies side by side to scale; the camera zooms from one to another.

    spec: bodies [{body, radius_km, label}], from (index fitted at start),
    to (index fitted at end), fit (share of the frame width the fitted body
    fills), gap_km (space between neighbours)."""
    bodies = spec["bodies"]
    gap = spec.get("gap_km", bodies[0]["radius_km"] * 0.6)
    xs, x = [], 0.0
    for b in bodies:
        x += b["radius_km"]
        xs.append(x)
        x += b["radius_km"] + gap
    fit = spec.get("fit", 0.55)
    p = ease(phase(t, dur * 0.12, dur * 0.7))

    def scale_for(i):
        return W * fit / (2 * bodies[i]["radius_km"])

    s0, s1 = scale_for(spec.get("from", 0)), scale_for(spec.get("to", len(bodies) - 1))
    s = math.exp(lerp(math.log(s0), math.log(s1), p))
    f0, f1 = xs[spec.get("from", 0)], xs[spec.get("to", len(bodies) - 1)]
    # The focus leaves the first body late, so it stays in view while the
    # second one's edge comes in, instead of the frame filling with the big one.
    focus = lerp(f0, f1, ease(phase(t, dur * 0.12, dur * 0.7)) ** 2.5)
    base_y = MID_Y + 60
    # A dot-sized body is named above with a tick to it, any other below. When
    # a neighbour's name takes that spot, a dot's or small body's name can move
    # to the other side of it, unless that puts it on another body, where it
    # would name that one.
    names, discs = [], []
    for i, b in enumerate(bodies):
        r = b["radius_km"] * s
        bx = W / 2 + (xs[i] - focus) * s
        by = base_y - r if spec.get("align") == "bottom" else MID_Y
        if bx + r < -50 or bx - r > W + 50:
            continue
        draw_body(c, b["body"], bx, by, r, spin=t * 0.5)
        # Saturn's rings reach 2.35 radii out on each side.
        reach = r * 2.35 if b["body"] == "saturn" else r
        disc = skia.Rect(bx - reach, by - r, bx + reach, by + r)
        discs.append(disc)
        text = b.get("label")
        # A body wider than the frame has no centre on screen to label.
        if not text or not (0 <= bx <= W) or r > W * 0.45:
            continue
        if r > DOT:
            ly = by + r + 62 if by + r + 62 < STAGE_BOTTOM else by + min(r * 0.2, 40)
            names.append({"r": r, "text": text, "x": _inside(text, bx, 42), "y": min(ly, STAGE_BOTTOM - 10),
                          "size": 42, "spare": by - r - 24 if r < SMALL else None, "disc": disc})
        else:
            names.append({"r": r, "text": text, "x": _inside(text, bx, 36), "y": by - 30, "size": 36,
                          "spare": by + 50, "disc": disc, "dot": (bx, by)})
    # Names are drawn after every body so none is covered, and the bigger
    # body's name keeps a crowded spot.
    names.sort(key=lambda n: -n["r"])
    fade = ease(phase(t, 0.2, 0.5))
    room = Room()
    for n in names:
        n["shown"] = room.place(n["text"], n["x"], n["y"], n["size"])
    for n in names:
        _label(c, n["text"], n["x"], n["y"], n["size"], alpha=fade * n["shown"])
        if "dot" in n and n["shown"] > 0:
            dx, dy = n["dot"]
            c.drawLine(dx, dy - 20, dx, dy - 6, paint(rgb("#ffffff", 0.8 * fade * n["shown"]), stroke=3))
    for n in names:
        if n["spare"] is not None and n["shown"] < 1:
            others = [d for d in discs if d is not n["disc"]]
            a = room.place(n["text"], n["x"], n["spare"], n["size"], most=1 - n["shown"], avoid=others)
            _label(c, n["text"], n["x"], n["spare"], n["size"], alpha=fade * a)


def fill(c, t, dur, spec, ctx):
    """Small bodies packing into a large one while a counter runs up.

    spec: big, small, count (number the counter ends on), count_label (the
    words shown when it ends), dots (how many dots to draw at the end)."""
    big_r = 280
    cx, cy = W / 2, MID_Y - 60
    draw_body(c, spec["big"], cx, cy, big_r, alpha=0.95)
    p = ease_out(phase(t, 0.3, dur * 0.75))
    n_dots = int(spec.get("dots", 1800) * p)
    spacing = 2 * big_r / math.sqrt(spec.get("dots", 1800) / 0.78)
    pts, row = [], 0
    y = cy - big_r + spacing / 2
    while y < cy + big_r:
        off = spacing / 2 if row % 2 else 0
        x = cx - big_r + spacing / 2 + off
        while x < cx + big_r:
            if (x - cx) ** 2 + (y - cy) ** 2 < (big_r - spacing / 2) ** 2:
                pts.append((x, y))
            x += spacing
        y += spacing * 0.87
        row += 1
    pts.sort(key=lambda q: (-(q[1]), q[0]))  # fill from the bottom up
    pnt = paint(rgb("#4aa8ff"))
    for x, y in pts[:n_dots]:
        c.drawCircle(x, y, spacing * 0.42, pnt)
    value = int(spec["count"] * p ** 3)
    shown = spec.get("count_label") if p >= 0.999 else f"{value:,}"
    _label(c, shown, W / 2, STAGE_BOTTOM - 90, 84, ACCENT)
    _label(c, spec.get("unit", ""), W / 2, STAGE_BOTTOM - 35, 40, alpha=0.9)


def line_up(c, t, dur, spec, ctx):
    """Earth and the Moon at their real distance, filled with Earths.

    spec: distance_km, earth_km (diameter), moon_km (diameter), count."""
    dist, ed, md = spec["distance_km"], spec["earth_km"], spec["moon_km"]
    total = dist + ed / 2 + md / 2
    s = (SAFE_RIGHT - SAFE_LEFT) / total
    y = MID_Y
    x0 = SAFE_LEFT + ed * s / 2
    draw_body(c, "earth", x0, y, ed * s / 2, spin=t)
    draw_body(c, "moon", x0 + dist * s, y, md * s / 2)
    n = spec["count"]
    p = phase(t, 0.6, dur * 0.7)
    shown = int(n * p + 0.0001)
    for i in range(1, shown + 1):
        local = clamp((n * p - (i - 1)))
        xx = x0 + i * ed * s
        if xx + ed * s / 2 > x0 + dist * s - md * s / 2 + 2:
            break
        draw_body(c, "earth", xx, y - (1 - ease_out(local)) * 140, ed * s / 2, alpha=ease_out(local))
    _label(c, "Earth", _inside("Earth", x0, 40), y + 120, 40)
    _label(c, "Moon", _inside("Moon", x0 + dist * s, 40), y + 120, 40)
    mid = (SAFE_LEFT + SAFE_RIGHT) / 2
    _label(c, f"{min(shown, n)}", mid, y - 140, 110, ACCENT)
    _label(c, spec.get("count_label", ""), mid, y - 60, 40, alpha=ease(phase(t, 0.6, 0.6)))
    bar_y = y + 200
    c.drawLine(x0, bar_y, x0 + dist * s, bar_y, paint(rgb("#ffffff", 0.7), stroke=4))
    for xx in (x0, x0 + dist * s):
        c.drawLine(xx, bar_y - 16, xx, bar_y + 16, paint(rgb("#ffffff", 0.7), stroke=4))
    _label(c, spec.get("distance_label", ""), mid, bar_y + 70, 42, alpha=ease(phase(t, 0.2, 0.6)))


def heights(c, t, dur, spec, ctx):
    """Mountain profiles to scale on one ground line, rising in turn.

    spec: peaks [{name, height_km, width_km, label, color}], top_km (height
    the stage shows)."""
    ground = STAGE_BOTTOM - 70
    top_km = spec["top_km"]
    s = (ground - STAGE_TOP - 40) / top_km
    peaks = spec["peaks"]
    span = sum(pk["width_km"] for pk in peaks) * 1.15
    # Peaks start right of the km column so no tick label sits under a peak's label.
    x = SAFE_LEFT + 110
    sx = min(s, (SAFE_RIGHT - x) / span)
    # Height scale on the left.
    step = spec.get("tick_km", 10)
    for k in range(0, int(top_km) + 1, step):
        yy = ground - k * s
        c.drawLine(SAFE_LEFT, yy, SAFE_RIGHT, yy, paint(rgb("#ffffff", 0.12), stroke=2))
        _label(c, f"{k} km", SAFE_LEFT, yy - 8, 30, alpha=0.75, align="left")
    for i, pk in enumerate(peaks):
        rise = ease_out(phase(t, 0.4 + i * dur * 0.25, 1.4))
        w = pk["width_km"] * sx
        h = pk["height_km"] * s * rise
        path = skia.Path()
        path.moveTo(x, ground)
        path.cubicTo(x + w * 0.3, ground - h * 0.15, x + w * 0.42, ground - h, x + w / 2, ground - h)
        path.cubicTo(x + w * 0.58, ground - h, x + w * 0.7, ground - h * 0.15, x + w, ground)
        path.close()
        c.save()
        c.clipPath(path, doAntiAlias=True)
        gradient_rect(c, skia.Rect(x, ground - h, x + w, ground),
                      [rgb(pk.get("color", "#c4562b")), rgb(pk.get("color2", "#5a2412"))])
        c.restore()
        if rise > 0.3:
            _label(c, pk["label"], _inside(pk["label"], x + w / 2, 40), ground - h - 24, 40, alpha=rise)
            _label(c, pk["name"], _inside(pk["name"], x + w / 2, 36), ground + 52, 36, alpha=rise)
        x += w + pk["width_km"] * sx * 0.15
    c.drawLine(SAFE_LEFT, ground, SAFE_RIGHT, ground, paint(rgb("#ffffff", 0.8), stroke=4))


def rings(c, t, dur, spec, ctx):
    """Saturn turning until its rings are edge-on, then a zoom on their edge.

    spec: tilt_from, tilt_to, zoom (true to end on the ring-edge close-up),
    width_label, thick_label."""
    p = ease(phase(t, 0.3, dur * 0.55))
    tilt = lerp(spec.get("tilt_from", 0.42), spec.get("tilt_to", 0.0), p)
    r = 150
    draw_body(c, "saturn", W / 2, MID_Y - 40, r, ring_tilt=max(tilt, 0.004))
    a = ease(phase(t, 0.4, 0.6))
    y = MID_Y + 230
    c.drawLine(W / 2 - 2.35 * r, y, W / 2 + 2.35 * r, y, paint(rgb(ACCENT, a), stroke=4))
    _label(c, spec.get("width_label", ""), W / 2, y + 60, 42, alpha=a)
    a2 = ease(phase(t, dur * 0.65, 0.6))
    if a2 > 0:
        _label(c, spec.get("thick_label", ""), W / 2, MID_Y - 290, 46, ACCENT, alpha=a2)
        c.drawLine(W / 2 + 2.2 * r, MID_Y - 260, W / 2 + 2.2 * r, MID_Y - 52,
                   paint(rgb(ACCENT, a2), stroke=3))


def float_tub(c, t, dur, spec, ctx):
    """Saturn bobbing in a bath of water: it is less dense than water."""
    tub = skia.Rect(110, MID_Y - 20, W - 110, STAGE_BOTTOM - 40)
    water_top = tub.top() + 120
    bob = math.sin(t * 2.2) * 10
    drop = ease_out(phase(t, 0.2, 1.2))
    sy = lerp(STAGE_TOP + 60, water_top + 20, drop) + bob * drop
    draw_body(c, "saturn", W / 2, sy, 120, ring_tilt=0.3)
    c.drawRect(skia.Rect(tub.left(), water_top + bob * 0.2, tub.right(), tub.bottom()),
               paint(rgb("#3fa9f5", 0.55)))
    c.drawRRect(skia.RRect.MakeRectXY(tub, 40, 40), paint(rgb("#ffffff", 0.9), stroke=10))
    _label(c, spec.get("label", ""), W / 2, tub.bottom() - 50, 44, alpha=ease(phase(t, 1.2, 0.6)))


def orbit(c, t, dur, spec, ctx):
    """A planet going round the Sun while a marker on it shows its spin.

    spec: body, year_days, day_days (one turn relative to the stars),
    retro (spins backwards), days (days shown over the beat)."""
    cx, cy, R = W / 2, MID_Y - 20, 300
    days = spec.get("days", spec["year_days"]) * ease(phase(t, 0.5, dur - 1.2))
    c.drawCircle(cx, cy, R, paint(rgb("#ffffff", 0.25), stroke=3))
    draw_body(c, "sun", cx, cy, 70)
    ang = -math.pi / 2 + math.tau * days / spec["year_days"]
    px, py = cx + R * math.cos(ang), cy + R * math.sin(ang)
    sweep = math.degrees(math.tau * days / spec["year_days"])
    arc = paint(rgb(ACCENT, 0.9), stroke=6)
    c.drawArc(skia.Rect(cx - R, cy - R, cx + R, cy + R), -90, sweep, False, arc)
    draw_body(c, spec["body"], px, py, 46)
    turn = math.tau * days / spec["day_days"] * (-1 if spec.get("retro") else 1)
    mx, my = px + 62 * math.cos(-math.pi / 2 + turn), py + 62 * math.sin(-math.pi / 2 + turn)
    c.drawLine(px, py, mx, my, paint(rgb("#ff5a5a"), stroke=6))
    c.drawCircle(mx, my, 9, paint(rgb("#ff5a5a")))
    _label(c, f"Day {int(days)}", W / 2, STAGE_BOTTOM - 70, 64, ACCENT)
    _label(c, spec.get("note", ""), W / 2, STAGE_BOTTOM, 38, alpha=ease(phase(t, 0.8, 0.6)))


def tilt(c, t, dur, spec, ctx):
    """Bodies side by side with their spin axes tilted.

    spec: bodies [{body, tilt_deg, label}]."""
    bodies = spec["bodies"]
    n = len(bodies)
    for i, b in enumerate(bodies):
        x = W * (i + 1) / (n + 1)
        y = MID_Y - 30
        r = 150 if n == 1 else 120
        p = ease(phase(t, 0.4 + i * 0.6, 1.4))
        a = math.radians(b["tilt_deg"] * p)
        c.save()
        c.rotate(math.degrees(a), x, y)
        draw_body(c, b["body"], x, y, r, spin=t * 0.8)
        c.drawLine(x, y - r * 1.5, x, y + r * 1.5, paint(rgb("#ffffff", 0.9), stroke=5))
        c.restore()
        _label(c, b["label"], x, y + r + 120, 44)
        _label(c, f"{b['tilt_label']}", x, y - r - 80, 48, ACCENT, alpha=p)


def stat(c, t, dur, spec, ctx):
    """One big figure with a body beside it.

    spec: body (optional), value, label, spin (true to turn the body)."""
    a = ease_out(phase(t, 0.1, 0.6))
    if spec.get("body"):
        draw_body(c, spec["body"], W / 2, MID_Y - 140, 170 * (0.8 + 0.2 * a),
                  spin=t * spec.get("spin_rate", 0.6), alpha=a)
    _label(c, spec["value"], W / 2, MID_Y + 170, spec.get("size", 120), ACCENT, alpha=a)
    _label(c, spec.get("label", ""), W / 2, MID_Y + 250, 46, alpha=ease(phase(t, 0.4, 0.6)))


def spot(c, t, dur, spec, ctx):
    """Jupiter's Great Red Spot zoomed, with Earths laid across it.

    spec: earths (how many Earth widths fit across the spot), jupiter_widths
    (how many Earth widths fit across Jupiter), label."""
    p = ease(phase(t, 0.2, dur * 0.45))
    cx, cy = W / 2, MID_Y
    jr = lerp(220, 1400, p)
    # The planet slides up as it grows so the spot ends at the stage centre.
    jy = cy - jr * 0.3 * p
    # spin = pi turns the icon's own spot to the far side; this scene draws
    # the spot itself at its true size.
    draw_body(c, "jupiter", cx, jy, jr, spin=math.pi)
    ex = 2 * jr / spec["jupiter_widths"]
    sw = ex * spec["earths"]
    sy = jy + jr * 0.3
    c.drawOval(skia.Rect(cx - sw / 2 - ex * 0.1, sy - ex * 0.55, cx + sw / 2 + ex * 0.1, sy + ex * 0.55),
               paint(rgb("#c1442e", 0.95)))
    a = ease(phase(t, dur * 0.5, 0.8))
    for i in range(spec["earths"]):
        draw_body(c, "earth", cx - sw / 2 + ex / 2 + i * ex, sy, ex / 2 * 0.96,
                  alpha=ease(phase(t, dur * 0.5 + i * 0.5, 0.5)))
    _label(c, spec.get("label", ""), W / 2, min(sy + ex * 0.55 + 80, STAGE_BOTTOM), 46, alpha=a)


def seasons(c, t, dur, spec, ctx):
    """Uranus at solstice: its axis points at the Sun, so one pole has
    constant daylight and the other half is dark. spec: label."""
    sx, ux, y, r = 150, 690, MID_Y - 40, 170
    draw_body(c, "sun", sx, y, 110)
    a = ease(phase(t, 0.2, 0.8))
    for k in range(-3, 4):
        yy = y + k * 45
        c.drawLine(sx + 140, yy, lerp(sx + 140, ux - r - 30, a), yy, paint(rgb(ACCENT, 0.7), stroke=5))
    c.save()
    c.rotate(97.77, ux, y)
    draw_body(c, "uranus", ux, y, r, spin=t * 0.8)
    c.drawLine(ux, y - r * 1.45, ux, y + r * 1.45, paint(rgb("#ffffff", 0.9), stroke=5))
    c.restore()
    # Night: everything facing away from the Sun.
    c.save()
    c.clipPath(skia.Path.Circle(ux, y, r), doAntiAlias=True)
    c.drawRect(skia.Rect(ux + 40, y - r, ux + r, y + r), paint(skia.Color(0, 0, 20, 205)))
    gradient_rect(c, skia.Rect(ux - 10, y - r, ux + 40, y + r),
                  [skia.Color(0, 0, 0, 0), skia.Color(0, 0, 20, 205)], vertical=False)
    c.restore()
    _label(c, "Sun", sx, y + 190, 40)
    _label(c, "daylight", ux - r - 10, y - r - 40, 38, ACCENT, alpha=a)
    _label(c, "dark winter", ux + r - 30, y + r + 70, 38, alpha=a)
    _label(c, spec.get("label", ""), W / 2, STAGE_BOTTOM - 10, 40, alpha=ease(phase(t, 0.8, 0.6)))


def elongation(c, t, dur, spec, ctx):
    """Venus's orbit inside Earth's, seen from above, with Earth at the
    bottom. Venus moves round its orbit until our line of sight just grazes
    it: its greatest elongation, where the angle between the Sun and Venus
    is widest.

    spec: ratio (Venus's orbit radius over Earth's), from_deg and to_deg
    (Venus's angle round the Sun from the Sun-Earth line, over the beat;
    to_deg defaults to the grazing point), side ("morning", to the left of
    the Sun as seen from Earth, or "evening"), angle_label (shown at the
    grazing point), note."""
    ratio = spec.get("ratio", 0.72)
    sx, sy = W / 2, MID_Y - 150
    re = 300
    rv = re * ratio
    ex, ey = sx, sy + re
    c.drawCircle(sx, sy, re, paint(rgb("#ffffff", 0.18), stroke=3))
    c.drawCircle(sx, sy, rv, paint(rgb("#ffffff", 0.35), stroke=3))
    draw_body(c, "sun", sx, sy, 58)
    draw_body(c, "earth", ex, ey, 34, spin=t * 0.8)
    side = -1 if spec.get("side", "morning") == "morning" else 1
    # The sight line grazes the orbit where the angle at Venus is a right
    # angle, so the Sun-Venus line makes acos(ratio) with the Sun-Earth line.
    graze = math.degrees(math.acos(ratio))
    p = ease(phase(t, 0.3, dur * 0.6))
    want = lerp(spec.get("from_deg", 15.0), spec.get("to_deg", graze), p)
    a = math.radians(want)
    vx, vy = sx + side * rv * math.sin(a), sy + rv * math.cos(a)
    c.drawLine(ex, ey, sx, sy, paint(rgb("#ffffff", 0.7), stroke=4))
    c.drawLine(ex, ey, ex + (vx - ex) * 1.3, ey + (vy - ey) * 1.3, paint(rgb(ACCENT, 0.9), stroke=5))
    draw_body(c, "venus", vx, vy, 24, spin=t * 0.2)
    sight = math.degrees(math.atan2(vy - ey, vx - ex))
    r_arc = 110
    c.drawArc(skia.Rect(ex - r_arc, ey - r_arc, ex + r_arc, ey + r_arc), -90.0, sight + 90.0,
              False, paint(rgb(ACCENT), stroke=6))
    grazing = abs(want - graze) < 0.5
    shown = spec["angle_label"] if grazing and spec.get("angle_label") else f"{abs(sight + 90):.0f}°"
    # Beside Earth's lower half: higher up, Venus's name passes over it as
    # Venus moves out to the grazing point.
    _label(c, shown, ex + side * 190, ey + 20, 60, ACCENT)
    if grazing:
        c.drawLine(sx, sy, vx, vy, paint(rgb("#ffffff", 0.45), stroke=3))
        ux, uy = (sx - vx) / rv, (sy - vy) / rv
        lx, ly = ex - vx, ey - vy
        ln = math.hypot(lx, ly)
        lx, ly = lx / ln, ly / ln
        q = 24
        sq = skia.Path()
        sq.moveTo(vx + ux * q, vy + uy * q)
        sq.lineTo(vx + (ux + lx) * q, vy + (uy + ly) * q)
        sq.lineTo(vx + lx * q, vy + ly * q)
        c.drawPath(sq, paint(rgb("#ffffff", 0.8), stroke=3))
    fade = ease(phase(t, 0.2, 0.5))
    _label(c, "Sun", sx, sy - 84, 36, alpha=fade)
    _label(c, "Earth", ex, ey + 80, 36, alpha=fade)
    _label(c, "Venus", _inside("Venus", vx + side * 80, 36), vy + 12, 36, alpha=fade)
    _label(c, spec.get("note", ""), W / 2, STAGE_BOTTOM - 10, 40, alpha=ease(phase(t, 0.8, 0.6)))


def light_trip(c, t, dur, spec, ctx):
    """A pulse of light crossing from one place to another while a clock
    counts the real travel time.

    spec: from and to (body names, or "voyager"), seconds (the real travel
    time), clock ("m:s" for minutes and seconds, "h" for hours), label,
    from_label, to_label, note."""
    ax, bx, y = SAFE_LEFT + 110, SAFE_RIGHT - 70, MID_Y - 40
    src, dst = spec.get("from", "sun"), spec.get("to", "earth")
    for body, x, r in ((src, ax, 95 if src == "sun" else 40), (dst, bx, 40)):
        if body == "voyager":
            _voyager(c, x, y)
        else:
            draw_body(c, body, x, y, r, spin=t * 0.4)
    p = phase(t, 0.6, max(0.1, dur - 1.6))
    x0 = ax + (100 if src == "sun" else 45)
    c.drawLine(x0, y, bx - 45, y, paint(rgb("#ffffff", 0.18), stroke=3))
    head = lerp(x0, bx - 45, p)
    if p > 0:
        gradient_rect(c, skia.Rect(x0, y - 4, head, y + 4), [rgb(ACCENT, 0.05), rgb(ACCENT, 0.9)],
                      vertical=False)
    if 0 < p < 1:
        c.drawCircle(head, y, 12, paint(rgb("#fff6c8")))
    secs = spec["seconds"] * p
    if spec.get("clock", "m:s") == "h":
        shown = f"{secs / 3600:.0f} hours"
    else:
        shown = f"{int(secs // 60)} min {int(secs % 60):02d} s"
    _label(c, shown, W / 2, y - 200, 92, ACCENT)
    _label(c, spec.get("label", ""), W / 2, y - 130, 40, alpha=ease(phase(t, 0.3, 0.6)))
    fade = ease(phase(t, 0.2, 0.5))
    _label(c, spec.get("from_label", ""), _inside(spec.get("from_label", ""), ax, 36), y + 150, 36, alpha=fade)
    _label(c, spec.get("to_label", ""), _inside(spec.get("to_label", ""), bx, 36), y + 110, 36, alpha=fade)
    _label(c, spec.get("note", ""), W / 2, STAGE_BOTTOM - 20, 40, alpha=ease(phase(t, 1.0, 0.6)))


def _voyager(c, x, y):
    """A small drawing of the Voyager probe: its dish, body and boom."""
    grey = rgb("#d8dde3")
    c.drawRect(skia.Rect(x - 18, y - 12, x + 18, y + 12), paint(grey))
    dish = skia.Path()
    dish.moveTo(x - 42, y - 26)
    dish.quadTo(x, y - 6, x + 42, y - 26)
    dish.close()
    c.drawPath(dish, paint(grey))
    c.drawLine(x + 18, y + 4, x + 80, y + 30, paint(rgb("#9aa4ad"), stroke=4))
    c.drawLine(x - 18, y + 4, x - 60, y + 40, paint(rgb("#9aa4ad"), stroke=4))


def speeds(c, t, dur, spec, ctx):
    """Bars for speeds, growing in turn on one scale, each with its figure.

    spec: bars [{label, value, shown, color?}], log (true draws the lengths
    on a log scale, for speeds hundreds of times apart)."""
    bars = spec["bars"]
    top = MID_Y - 75 * len(bars) + 40
    big = max(b["value"] for b in bars)
    small = min(b["value"] for b in bars)
    width = SAFE_RIGHT - SAFE_LEFT
    step = min(dur * 0.22, 2.5)
    for i, b in enumerate(bars):
        g = ease_out(phase(t, 0.4 + i * step, 1.2))
        if spec.get("log"):
            frac = 0.1 + 0.9 * math.log(b["value"] / small) / math.log(big / small)
        else:
            frac = b["value"] / big
        y = top + i * 150
        if g > 0:
            c.drawRRect(skia.RRect.MakeRectXY(
                skia.Rect(SAFE_LEFT, y, SAFE_LEFT + max(54, width * frac * g), y + 54), 27, 27),
                paint(rgb(b.get("color", ACCENT), 0.9)))
        _label(c, b["label"], SAFE_LEFT, y - 18, 36, alpha=g, align="left")
        inside = frac * g > 0.55
        _label(c, b["shown"], SAFE_LEFT + (24 if inside else max(54, width * frac * g) + 20), y + 41, 38,
               alpha=ease(phase(t, 0.9 + i * step, 0.5)), align="left")
    if spec.get("log"):
        _label(c, "bar lengths on a log scale", W / 2, STAGE_BOTTOM - 10, 30, alpha=0.7)


def pulsar(c, t, dur, spec, ctx):
    """A spinning neutron star with two beams swinging round like a
    lighthouse's, slowed down so the eye can follow, over an optional
    photograph.

    spec: shown_rate (drawn turns a second), real (the real rate, as text),
    label, backdrop (an imagery name), fade_in (false keeps the photo up from
    the first frame, as a loop needs)."""
    from . import imagery
    name = spec.get("backdrop")
    if name and imagery.enabled() and imagery.available(name):
        fade = ease(phase(t, 0, 0.8)) if spec.get("fade_in", True) else 1.0
        imagery.draw_photo(c, name, skia.Rect(0, 0, W, H), alpha=0.75 * fade)
    cx, cy = W / 2, MID_Y - 40
    ang = math.tau * spec.get("shown_rate", 0.5) * t
    tilt = math.radians(28)
    for d in (ang, ang + math.pi):
        # The beams sit off the spin axis, so each sweeps a cone; seen from
        # the side the far end swings left and right and brightens as it
        # turns toward us.
        toward = math.cos(d)
        up = 1 if d == ang else -1
        tip_x = cx + math.sin(tilt) * math.sin(d) * 900
        tip_y = cy - up * math.cos(tilt) * 560
        half = 50 + 50 * max(0.0, toward)
        beam = skia.Path()
        beam.moveTo(cx, cy)
        beam.lineTo(tip_x - half, tip_y)
        beam.lineTo(tip_x + half, tip_y)
        beam.close()
        c.drawPath(beam, paint(rgb("#bfe3ff", 0.2 + 0.6 * max(0.0, toward))))
    c.drawLine(cx, cy - 320, cx, cy + 320, paint(rgb("#ffffff", 0.3), stroke=3))
    glow = paint(rgb("#9fd2ff", 0.6))
    glow.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 18))
    c.drawCircle(cx, cy, 46, glow)
    c.drawCircle(cx, cy, 30, paint(rgb("#eef7ff")))
    fade = ease(phase(t, 0.3, 0.6))
    _label(c, spec.get("real", ""), W / 2, STAGE_BOTTOM - 80, 76, ACCENT, alpha=fade)
    _label(c, spec.get("label", ""), W / 2, STAGE_BOTTOM - 20, 40, alpha=fade)


def _map(c, t, dur, spec, ctx):
    from .mapview import map_scene
    map_scene(c, t, dur, spec, ctx)


SCENES = {f.__name__: f for f in (compare, fill, line_up, heights, rings, float_tub,
                                   orbit, tilt, stat, spot, seasons, elongation,
                                   light_trip, speeds, pulsar)}
SCENES["map"] = _map


# Sounds: [(seconds into the beat, kind)] from the same timing the scenes draw.

def _line_up_sounds(spec, dur):
    n = spec["count"]
    return count_events(lambda t: n * phase(t, 0.6, dur * 0.7), dur, "pop")


def _heights_sounds(spec, dur):
    return [(0.4 + i * dur * 0.25, "thump") for i in range(len(spec["peaks"]))
            if 0.4 + i * dur * 0.25 < dur]


def _stat_sounds(spec, dur):
    return [(0.1, "chime")]


def _speeds_sounds(spec, dur):
    step = min(dur * 0.22, 2.5)
    return [(0.4 + i * step, "pop") for i in range(len(spec["bars"])) if 0.4 + i * step < dur]


def _light_trip_sounds(spec, dur):
    # A chime as the light arrives.
    at = 0.6 + max(0.1, dur - 1.6)
    return [(at, "chime")] if at < dur else []


def _pulsar_sounds(spec, dur):
    # A tick each time a beam swings past the front, at the drawn rate.
    rate = spec.get("shown_rate", 0.5)
    return count_events(lambda t: 2 * rate * t + 0.5, dur, "tick")


def _elongation_sounds(spec, dur):
    # A chime when Venus reaches the grazing point.
    return [(0.3 + dur * 0.6, "chime")]


SOUNDS = {"line_up": _line_up_sounds, "heights": _heights_sounds, "stat": _stat_sounds,
          "speeds": _speeds_sounds, "light_trip": _light_trip_sounds,
          "pulsar": _pulsar_sounds, "elongation": _elongation_sounds}
