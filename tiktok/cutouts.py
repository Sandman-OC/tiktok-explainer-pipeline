"""Make the cut-paper and felt pictures the wild cards move about, with ComfyUI.

    python -m tiktok.cutouts [name ...]     draw the named pictures (default:
                                            every one that has no file yet)

assets/paper/art.json and assets/felt/art.json list each picture in words,
with a seed:

    scenes    a whole 1080x1920 background, saved as <name>.jpg
    props     one object, cut out of a plain green sheet and saved as <name>.png

A prop is cut out by colour, so none can be green. Where the sheet still tints
one, a lower "green" (0.85 when not given) takes more of it out. Change a picture's seed for
another try, and look at every new one before using it. The pictures as
ComfyUI drew them stay in cache/art. Needs requirements-art.txt.
"""
import argparse
import json

import numpy as np

from . import comfy
from .config import CACHE, FELT_ART, PAPER_ART, H, W

FILLS = "The scene fills the entire picture edge to edge with no border and no white margin. No people, no text, no letters."
ALONE = ("lit from the upper left, the whole object in frame with wide empty margin, isolated on a perfectly flat plain "
         "solid bright green background, no shadow on the background. No text, no letters.")
# For each material: its folder, and the words added to every scene and prop.
MATERIALS = {
    "paper": (PAPER_ART,
              "Handmade miniature paper-craft diorama, layered cut paper with visible paper grain, crisp cut edges and "
              f"soft drop shadows, stop-motion animation set, bright studio lighting. {FILLS}",
              "Handmade cut-paper craft object with visible paper grain and crisp layered cut edges, stop-motion prop, "
              + ALONE),
    "felt": (FELT_ART,
             "Handmade miniature diorama made of needle-felted wool and stitched felt fabric, soft visible wool fibres, "
             f"stop-motion animation set, moody cinematic wildlife documentary lighting. {FILLS}",
             "Handmade needle-felted wool craft object with soft visible wool fibres, stop-motion prop, lit softly and "
             "evenly from every side with no dark shading, " + ALONE.removeprefix("lit from the upper left, ")),
}
PROP_SIZE = 640         # longest side of a saved prop, in pixels


def cut_out(image, green=0.85):
    """The object on a green sheet as BGRA, cropped to its edges. Its shadow
    falls on the sheet and stays green, so it is cut away with it. green is
    the most green a warm colour keeps, from 0 (its blue) to 1 (its red)."""
    b, g, r = (image[..., k].astype(np.float32) for k in range(3))
    # Measured as a difference, not a share: the sheet leads by 65 or more
    # even in shadow, while its reflection on a black object leads by under 35.
    lead = g - np.maximum(b, r)
    alpha = np.clip((62 - lead) / 24, 0, 1)
    # A deep shadow on the sheet leads by little, but is nothing but green.
    alpha = np.minimum(alpha, np.clip((0.75 - lead / np.maximum(g, 1)) / 0.15, 0, 1))
    # The sheet throws green light on the object. No prop is green, so green
    # never needs to pass a warm yellow, or the blue of a cold colour.
    most = np.where(r > b, b + green * (r - b), b)
    out = np.dstack([b, np.minimum(g, most), r, alpha * 255])
    rows, cols = np.nonzero(alpha > 0.5)
    if not len(rows):
        raise ValueError("nothing but green in the picture")
    return out[rows.min():rows.max() + 1, cols.min():cols.max() + 1].round().astype(np.uint8)


def _largest_piece(image):
    """Only the object: specks elsewhere on the sheet are dropped."""
    import cv2
    count, marks, stats, _ = cv2.connectedComponentsWithStats((image[..., 3] > 40).astype(np.uint8))
    keep = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    out = image.copy()
    out[marks != keep] = 0
    x, y, w, h = stats[keep, :4]
    return out[y:y + h, x:x + w]


def listed(material):
    return json.loads((MATERIALS[material][0] / "art.json").read_text(encoding="utf-8"))


def cut_out_wool(image, green=0.85):
    """cut_out for felted wool. Pale wool takes on so much of the sheet's
    green underneath that colour alone eats into it, so the edge is found from
    what is certain on each side of it (GrabCut)."""
    import cv2
    b, g, r = (image[..., k].astype(np.float32) for k in range(3))
    lead = (g - np.maximum(b, r)) / np.maximum(g, 1)
    marks = np.where(lead > 0.42, cv2.GC_PR_BGD, cv2.GC_PR_FGD).astype(np.uint8)
    marks[lead < 0.12] = cv2.GC_FGD
    edge = 60
    marks[:edge], marks[-edge:], marks[:, :edge], marks[:, -edge:] = (cv2.GC_BGD,) * 4
    cv2.setRNGSeed(1)
    cv2.grabCut(image, marks, None, np.zeros((1, 65)), np.zeros((1, 65)), 6, cv2.GC_INIT_WITH_MASK)
    solid = np.isin(marks, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
    solid = cv2.morphologyEx(solid, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    outlines, _ = cv2.findContours(solid, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    inside = cv2.drawContours(np.zeros_like(solid), [max(outlines, key=cv2.contourArea)], -1, 255, cv2.FILLED)
    alpha = cv2.GaussianBlur(cv2.erode(inside, np.ones((13, 13), np.uint8)), (0, 0), 1.2)
    # Green bounced onto grey, white or blue wool is taken down to the wool's own shade.
    most = np.where(r > b + 25, b + green * (r - b), np.maximum(b, r))
    out = np.dstack([b, np.minimum(g, most), r, alpha])
    rows, cols = np.nonzero(inside)
    return out[rows.min():rows.max() + 1, cols.min():cols.max() + 1].round().astype(np.uint8)


def make(name, material, redraw=False):
    import cv2
    folder, scene_words, prop_words = MATERIALS[material]
    art = listed(material)
    scene = name in art["scenes"]
    spec = art["scenes" if scene else "props"][name]
    raw = CACHE / "art" / material / f"{name}-{spec['seed']}.png"
    if redraw or not raw.exists():
        raw.parent.mkdir(parents=True, exist_ok=True)
        size = (1088, H) if scene else (1024, 1024)
        png, = comfy.run(comfy.picture(f"{spec['words']} {scene_words if scene else prop_words}", *size, spec["seed"]))
        raw.write_bytes(png)
    image = cv2.imread(str(raw))
    if scene:
        out = folder / f"{name}.jpg"
        cv2.imwrite(str(out), cv2.resize(image, (W, H), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 90])
        return out
    cut = cut_out_wool if material == "felt" else cut_out
    piece = _largest_piece(cut(image, spec.get("green", 0.85)))
    k = PROP_SIZE / max(piece.shape[:2])
    if k < 1:
        piece = cv2.resize(piece, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    out = folder / f"{name}.png"
    cv2.imwrite(str(out), piece)
    return out


def main():
    ap = argparse.ArgumentParser(description="Make cut-paper and felt pictures for the wild cards")
    ap.add_argument("names", nargs="*")
    ap.add_argument("--redraw", action="store_true", help="draw again even if ComfyUI's own picture is cached")
    args = ap.parse_args()
    made_of = {n: m for m in MATERIALS for part in listed(m).values() for n in part}
    missing = [n for n, m in made_of.items()
               if not any((MATERIALS[m][0] / f"{n}{ext}").exists() for ext in (".jpg", ".png"))]
    for name in args.names or missing:
        print(make(name, made_of[name], args.redraw), flush=True)


if __name__ == "__main__":
    main()
