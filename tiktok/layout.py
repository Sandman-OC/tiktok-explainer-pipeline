"""Where the words sit on every frame, and the check verify makes of them.

While a video renders, every piece of text is noted with the box its letters
cover and how visible it is, under one of three roles: a diagram "label", a
burned-in "caption" (the speech bubble's words, in the anime style), or the
still "title" layer (brand, hook title and credit). render writes the notes
to layout.json beside the video, and verify fails the video when, on any
frame, a visible label

- reaches into the rows a caption covers,
- overlaps another visible label, or
- overlaps the title layer.

A note is [role, text, left, top, right, bottom, visibility], in frame pixels."""
import contextlib
import json

import skia

# A label counts once its letters are more than half visible. Two labels
# crossfading in one place are never both over half visible at once, so a
# scene change is not a fault, while two labels that both stay are.
VISIBLE = 0.5

_notes = None     # the list notes go into while recording, else None
_fade = 1.0       # how visible the layer being drawn is


@contextlib.contextmanager
def recording():
    """Collect the notes of everything drawn inside into the list it yields.
    A recording inside another keeps its notes apart from the outer one's."""
    global _notes
    outer, _notes = _notes, []
    try:
        yield _notes
    finally:
        _notes = outer


@contextlib.contextmanager
def faded(alpha):
    """Text drawn inside shows at alpha times its own opacity: the layers
    of a crossfade, where the incoming scene covers the outgoing one."""
    global _fade
    outer, _fade = _fade, _fade * alpha
    try:
        yield
    finally:
        _fade = outer


def note(c, role, text, rect, alpha):
    """Record text drawn on canvas c inside rect, in the canvas's own units."""
    if _notes is None or rect.isEmpty():
        return
    box = c.getTotalMatrix().mapRect(rect)
    # Letters outside the canvas's clip, such as the anime style's screen,
    # are never seen.
    if not box.intersect(skia.Rect.Make(c.getDeviceClipBounds())):
        return
    _notes.append([role, text, round(box.left()), round(box.top()), round(box.right()),
                   round(box.bottom()), round(alpha * _fade, 2)])


def write(path, fps, title, frames):
    record = {"fps": fps, "title": title, "frames": frames}
    path.write_text(json.dumps(record, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def _overlap(a, b):
    return a[2] < b[4] and b[2] < a[4] and a[3] < b[5] and b[3] < a[5]


def faults(record):
    """{(kind, text, other): [frame numbers]} for every fault in a layout
    record; kind is "caption", "overlap" or "title"."""
    found = {}
    title = [n for n in record["title"] if n[6] > VISIBLE]
    for k, notes in enumerate(record["frames"]):
        labels = [n for n in notes if n[0] == "label" and n[6] > VISIBLE]
        captions = [n for n in notes if n[0] == "caption"]
        if captions:
            top, bottom = min(n[3] for n in captions), max(n[5] for n in captions)
            for n in labels:
                if n[3] < bottom and n[5] > top:
                    found.setdefault(("caption", n[1], ""), []).append(k)
        for i, a in enumerate(labels):
            for b in labels[i + 1:]:
                if _overlap(a, b):
                    pair = sorted((a[1], b[1]))
                    found.setdefault(("overlap", pair[0], pair[1]), []).append(k)
            for b in title:
                if _overlap(a, b):
                    found.setdefault(("title", a[1], b[1]), []).append(k)
    return found


def problems(record):
    """One line per fault, saying how long it lasts and when it starts."""
    fps = record["fps"]
    out = []
    for (kind, text, other), frames in sorted(faults(record).items(), key=lambda kv: kv[1][0]):
        when = f"for {len(frames) / fps:.1f} s from {frames[0] / fps:.1f} s"
        if kind == "caption":
            out.append(f"label '{text}' sits in the caption line {when}")
        elif kind == "overlap":
            out.append(f"labels '{text}' and '{other}' overlap {when}")
        else:
            out.append(f"label '{text}' runs into the title text '{other}' {when}")
    return out


def check(folder):
    """The layout problems of a finished post folder."""
    path = folder / "layout.json"
    if not path.exists():
        return ["layout.json missing, so its labels cannot be checked; render it again"]
    return problems(json.loads(path.read_text(encoding="utf-8")))
