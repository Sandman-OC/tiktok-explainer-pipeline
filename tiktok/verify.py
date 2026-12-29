"""Check every finished post folder before a batch goes to upload.

    python -m tiktok.verify [out/<account>/<topic> ...]

For each folder: the video is H.264 + AAC, 1080x1920 at 30 fps, 45-90 s
long (7-10 s for the loop format), with no title or author metadata; its
last frame matches its first, so TikTok's replay has no jump; no diagram
label sits in the caption line or on another label or the title, on any
frame (from the render's layout.json, tiktok/layout.py); the cover,
caption, AI-label record and a passed fact-check are present. It also writes
contact.png, five frames side by side, for a quick look."""
import json
import re
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg

import numpy as np

from . import gamehold, layout
from .config import FPS, H, MAX_SECONDS, MIN_SECONDS, OUT, W
from .rules import LOOP_SECONDS

# Mean difference, in 0-255 grey levels at a quarter of full size, below
# which the last frame counts as the first one again. Measured on rendered
# videos: a returning end leaves about 0.3, while a frame one to three seconds
# before the end leaves only 3 to 4.5, because the title, brand and dark
# backdrop stay put. The limit sits between the two.
SEAM_LIMIT = 1.5


def probe(video: Path) -> dict:
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    err = subprocess.run([ff, "-hide_banner", "-i", str(video)], capture_output=True,
                         text=True, encoding="utf-8", errors="replace").stderr
    dur = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    v = re.search(r"Video: (\w+).*?, (\d+)x(\d+).*?, ([\d.]+) fps", err)
    a = re.search(r"Audio: (\w+).*?, (\d+) Hz", err)
    meta = re.findall(r"^\s{4}(title|artist|author|comment)\s*:", err, re.M)
    return {"seconds": int(dur[1]) * 3600 + int(dur[2]) * 60 + float(dur[3]) if dur else 0,
            "vcodec": v[1] if v else None, "width": int(v[2]) if v else 0,
            "height": int(v[3]) if v else 0, "fps": float(v[4]) if v else 0,
            "acodec": a[1] if a else None, "rate": int(a[2]) if a else 0, "metadata": meta}


def contact_sheet(video: Path, seconds: float, path: Path):
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    times = [seconds * f for f in (0.04, 0.25, 0.5, 0.75, 0.96)]
    inputs = []
    for t in times:
        inputs += ["-ss", f"{t:.2f}", "-i", str(video)]
    chain = "".join(f"[{i}:v]scale=270:480[v{i}];" for i in range(5))
    chain += "".join(f"[v{i}]" for i in range(5)) + "hstack=inputs=5"
    subprocess.run([ff, "-y", "-loglevel", "error", *inputs, "-filter_complex", chain,
                    "-frames:v", "1", str(path)], check=True)


def _grey(args):
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    raw = subprocess.run([ff, "-loglevel", "error", *args, "-vf", "scale=270:480,format=gray",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, 480, 270)
    return frames.astype(np.float32)


def loop_seam(video: Path) -> float:
    """Mean grey-level difference between the first and the last frame."""
    first = _grey(["-i", str(video), "-frames:v", "1"])[0]
    last = _grey(["-sseof", "-0.5", "-i", str(video)])[-1]
    return float(np.mean(np.abs(first - last)))


def check(folder: Path) -> list:
    gamehold.wait_while_playing(f"verify of {folder.name}")
    problems = []
    for name in ("video.mp4", "cover.png", "caption.txt", "ai-label.json", "factcheck.md"):
        if not (folder / name).exists():
            problems.append(f"{name} missing")
    if problems:
        return problems
    p = probe(folder / "video.mp4")
    if (p["width"], p["height"]) != (W, H):
        problems.append(f"size {p['width']}x{p['height']}")
    if abs(p["fps"] - FPS) > 0.01:
        problems.append(f"{p['fps']} fps")
    manifest = folder / "manifest.json"
    fmt = json.loads(manifest.read_text(encoding="utf-8")).get("format") if manifest.exists() else None
    lo, hi = LOOP_SECONDS if fmt == "loop" else (MIN_SECONDS, MAX_SECONDS)
    # A container's duration can run a frame past its last frame's time.
    if not lo <= p["seconds"] <= hi + 1.5 / FPS:
        problems.append(f"{p['seconds']:.1f} s long")
    p["loop_seam"] = round(loop_seam(folder / "video.mp4"), 2)
    if p["loop_seam"] > SEAM_LIMIT:
        problems.append(f"last frame differs from the first by {p['loop_seam']} grey levels")
    problems += layout.check(folder)
    if p["vcodec"] != "h264" or p["acodec"] != "aac":
        problems.append(f"codecs {p['vcodec']}/{p['acodec']}")
    if p["metadata"]:
        problems.append("metadata tags " + ", ".join(p["metadata"]))
    if "Result: PASSED" not in (folder / "factcheck.md").read_text(encoding="utf-8"):
        problems.append("fact-check did not pass")
    json.loads((folder / "ai-label.json").read_text(encoding="utf-8"))
    contact_sheet(folder / "video.mp4", p["seconds"], folder / "contact.png")
    (folder / "probe.json").write_text(json.dumps(p, indent=2), encoding="utf-8")
    return problems


def main(argv=None):
    args = [Path(a) for a in (argv if argv is not None else sys.argv[1:])]
    folders = args or sorted(d for d in OUT.glob("*/*") if d.is_dir())
    bad = 0
    for f in folders:
        problems = check(f)
        p = json.loads((f / "probe.json").read_text()) if (f / "probe.json").exists() else {}
        status = "ok" if not problems else "FAIL: " + "; ".join(problems)
        print(f"{f.parent.name}/{f.name}: {p.get('seconds', 0):.1f} s, "
              f"{p.get('width')}x{p.get('height')} {p.get('fps')} fps {p.get('vcodec')}/{p.get('acodec')}: {status}")
        bad += bool(problems)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
