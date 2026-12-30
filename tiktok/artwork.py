"""Make a new opening shot for the wildcard-comfyui style, with ComfyUI.

    python -m tiktok.artwork picture <name>     draw the still picture
    python -m tiktok.artwork clip <name>        move it, for 3.6 seconds
    python -m tiktok.artwork mouths <name>      give the person in it mouth shapes

Each opening is a folder in assets/anime/openings. Write its shot.json first:

    picture   what the still shows, in words
    like      pictures in assets/anime whose characters or style it keeps (may be [])
    motion    how it moves; a speaker's head must stay almost still
    seed      any whole number; change it for another try
    speaker   only when the person on screen is the one heard: who (a name from
              the topic's cast), head [left, top, size] of a square around the
              head, mouth [x, y, half width, half height] of the area that may
              change, down to the chin, and beard (true or false)

Look at the picture before the clip, and measure head and mouth on it. The
still and a sheet of the mouth shapes go to cache/art/<name>, to look at.
Characters are original, adult and fully clothed. Needs requirements-art.txt.
"""
import argparse
import json
import subprocess

import imageio_ffmpeg
import numpy as np

from . import comfy, lipsync
from .config import ANIME_ART, CACHE, H, W

OPENINGS = ANIME_ART / "openings"
SIZE = (720, 1280)      # Wan's size for a 1080x1920 shot
FRAMES = 57
STYLE = "2D anime style, original adult characters, fully clothed."
KEEP = "One continuous shot, 2D anime style, the drawing style and colours stay the same."
SOFT = 0.30             # share of the mouth area's edge over which an edit fades in

# "pucker" is not asked for: it is the round mouth, drawn smaller.
SAY = {
    "shut": "closed, lips gently together in a relaxed straight line, no teeth showing",
    "small": "slightly open, a small narrow gap between the lips, as if saying 'uh'",
    "wide": "open wide sideways with the upper teeth showing, as if saying 'ee'",
    "open": "open in the middle of a calm spoken word, as if saying 'ah', about as tall as it is wide, not shouting, "
            "dark red inside",
    "round": "open in a small round O shape, as if saying 'oh'",
    "bite": "almost closed, with the upper front teeth resting on the lower lip, as if saying 'fff'",
}
PUCKER = 0.62


def _cv2():
    # Only this maker needs OpenCV; the pipeline draws and renders without it.
    import cv2
    return cv2


def _decode(png):
    cv2 = _cv2()
    return cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)


def _png(image):
    return _cv2().imencode(".png", image)[1].tobytes()


def _fit(image, w, h):
    cv2 = _cv2()
    return cv2.resize(image, (w, h), interpolation=cv2.INTER_AREA if w < image.shape[1] else cv2.INTER_LANCZOS4)


def make_picture(name, shot):
    refs = [comfy.upload(_png(_cv2().imread(str(ANIME_ART / p)))) for p in shot["like"]]
    png, = comfy.run(comfy.picture(f"{shot['picture']} {STYLE}", 1088, H, shot["seed"], refs))
    folder = CACHE / "art" / name
    folder.mkdir(parents=True, exist_ok=True)
    _cv2().imwrite(str(folder / "still.png"), _fit(_decode(png), W, H))
    return folder / "still.png"


def _still(name):
    image = _cv2().imread(str(CACHE / "art" / name / "still.png"))
    if image is None:
        raise SystemExit(f"make the picture first: python -m tiktok.artwork picture {name}")
    return image


def make_clip(name, shot):
    start = comfy.upload(_png(_fit(_still(name), *SIZE)))
    pictures = comfy.run(comfy.motion(f"{shot['motion']} {KEEP}", start, *SIZE, FRAMES, shot["seed"]))
    out = OPENINGS / name / "clip.mp4"
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", "16",
                    "-c:v", "png", "-i", "-", "-vf", f"scale={W}:{H}:flags=lanczos", "-c:v", "libx264", "-crf", "16",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)], input=b"".join(pictures), check=True)
    _write(name, {})
    return out


def _write(name, heads):
    (OPENINGS / name / "clip.json").write_text(json.dumps({"top": 0, "heads": heads}, separators=(",", ":")),
                                               encoding="utf-8")


def _ellipse(size, x, y, rx, ry, soft):
    """1 inside the ellipse, falling to 0 over the outer `soft` share of it."""
    rows, cols = np.mgrid[:size, :size].astype(np.float32)
    return np.clip((1 - np.hypot((cols - x) / rx, (rows - y) / ry)) / soft, 0, 1)


def _line_up(reference, moved, area, start, kind):
    """The 2x3 matrix taking the reference's pixels to where they are in
    `moved`, judged on `area` alone."""
    cv2 = _cv2()
    a, b = (cv2.GaussianBlur(cv2.cvtColor(i, cv2.COLOR_BGR2GRAY), (0, 0), 1.5) for i in (reference, moved))
    stop = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 80, 1e-6)
    return cv2.findTransformECC(a, b, start.copy(), kind, stop, (area > 0.5).astype(np.uint8) * 255, 5)[1]


def fit_mouth(face, edit, mouth, scale=1.0):
    """The mouth of an edited face as premultiplied BGRA over the original.

    An edited face never lands exactly where the original was, so it is lined
    up on the parts that did not change and matched to the skin's colour, and
    only the area round the mouth is used. `mouth` is measured in the square."""
    cv2 = _cv2()
    size, (x, y, rx, ry) = len(face), mouth
    big = size / 300
    around = (_ellipse(size, x, y - 45 * big, 95 * big, 95 * big, 0.2)
              * (1 - _ellipse(size, x, y, rx * 1.15, ry * 1.15, 0.2)))
    place = _line_up(face, edit, around, np.eye(2, 3, dtype=np.float32), cv2.MOTION_EUCLIDEAN)
    edit = cv2.warpAffine(edit, place, (size, size), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                          borderMode=cv2.BORDER_REPLICATE)
    ring = _ellipse(size, x, y, rx * 1.5, ry * 1.4, 0.1) * (1 - _ellipse(size, x, y, rx, ry, 0.1)) > 0.5
    edit = np.clip(edit + np.median(face[ring].astype(np.float32) - edit[ring], axis=0), 0, 255).astype(np.float32)
    if scale != 1:
        # Cut close as well, so that the shrunken chin does not show.
        edit = cv2.warpAffine(edit, np.float32([[scale, 0, x * (1 - scale)], [0, scale, y * (1 - scale)]]),
                              (size, size), flags=cv2.INTER_AREA)
        rx, ry = rx * scale, ry * scale
    alpha = _ellipse(size, x, y, rx, ry, SOFT)
    alpha = (alpha * alpha * (3 - 2 * alpha))[..., None]
    return np.dstack([edit * alpha, alpha * 255])


def follow(still, frames, head, mouth):
    """Where the head is in every picture of the clip, as 2x3 matrices from the
    still's pixels, smoothed over three pictures."""
    (left, top, size), (x, y, rx, ry), big = head, mouth, head[2] / 300
    ref = still[top:top + size, left:left + size]
    # Nose, cheeks and chin move with the mouth. The eyes blink, so they are left out.
    area = (_ellipse(size, x - left, y - top - 10 * big, 85 * big, 75 * big, 0.2)
            * (1 - _ellipse(size, x - left, y - top, rx * 0.8, ry * 0.5, 0.2)))
    shift = np.array([[1, 0, left], [0, 1, top], [0, 0, 1]], np.float64)
    place, places = np.eye(2, 3, dtype=np.float32), []
    for f in frames:
        place = _line_up(ref, f[top:top + size, left:left + size], area, place, _cv2().MOTION_AFFINE)
        places.append((shift @ np.vstack([place, [0, 0, 1]]) @ np.linalg.inv(shift))[:2])
    places = np.array(places)
    smooth = places.copy()
    smooth[1:-1] = (places[:-2] + 2 * places[1:-1] + places[2:]) / 4
    return smooth


def lost(places):
    """Whether the head was lost on the way. Heads followed well stay between
    0.87 and 1.33 times the area they start with; one that turns away
    collapses to nearly none, and its mouth would vanish mid-word."""
    area = np.linalg.det(np.asarray(places)[:, :, :2])
    return bool(area.min() < 0.75 or area.max() > 1.5)


def make_mouths(name, shot):
    cv2, person, still = _cv2(), shot["speaker"], _still(name)
    (left, top, size), mouth = person["head"], person["mouth"]
    square = still[top:top + size, left:left + size]
    inside = [mouth[0] - left, mouth[1] - top, *mouth[2:]]
    clip = cv2.VideoCapture(str(OPENINGS / name / "clip.mp4"))
    frames = []
    while (read := clip.read())[0]:
        frames.append(read[1])
    places = follow(still, frames, person["head"], mouth)
    if lost(places):
        raise SystemExit("the head turns too far to keep a mouth on it; change the motion or the seed and make "
                         "the clip again")
    source, edits = _png(_fit(square, 1024, 1024)), {}
    for shape, words in SAY.items():
        prompt = (f"Change only the person's mouth: the mouth is {words}. Keep the eyes, nose, face shape, hair, skin, "
                  "clothes, background, framing, line work and colours exactly the same. 2D anime drawing.")
        png, = comfy.run(comfy.picture(prompt, 1024, 1024, shot["seed"], [comfy.upload(source)]))
        edits[shape] = _fit(_decode(png), size, size)
    patches = {shape: fit_mouth(square, edit, inside) for shape, edit in edits.items()}
    if person["beard"]:
        patches["pucker"] = patches["round"]      # a shrunken beard does not meet the one round it
    else:
        small = fit_mouth(square, edits["round"], inside, PUCKER)
        patches["pucker"] = small + patches["shut"] * (1 - small[..., 3:] / 255)
    looks = []
    for shape in lipsync.SHAPES:
        patch = patches[shape]
        alpha = patch[..., 3:]
        plain = np.dstack([patch[..., :3] * 255 / np.maximum(alpha, 1), alpha])
        cv2.imwrite(str(OPENINGS / name / f"{person['who']}-{shape}.png"),
                    np.clip(plain, 0, 255).round().astype(np.uint8))
        looks.append(np.clip(square * (1 - alpha / 255) + patch[..., :3], 0, 255).astype(np.uint8))
    _write(name, {person["who"]: {"at": [left, top], "places": places.round(5).tolist()}})
    sheet = CACHE / "art" / name / "mouths.jpg"
    cv2.imwrite(str(sheet), np.hstack([square, *looks]))
    return sheet


STEPS = {"picture": make_picture, "clip": make_clip, "mouths": make_mouths}


def main():
    ap = argparse.ArgumentParser(description="Make an opening shot for the wildcard-comfyui style")
    ap.add_argument("step", choices=STEPS)
    ap.add_argument("name", help="its folder in assets/anime/openings")
    args = ap.parse_args()
    shot = json.loads((OPENINGS / args.name / "shot.json").read_text(encoding="utf-8"))
    print(STEPS[args.step](args.name, shot))


if __name__ == "__main__":
    main()
