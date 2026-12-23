# Fact-checked explainer video pipeline

A local pipeline that turns a short topic file into a finished vertical explainer video for TikTok, Reels or YouTube Shorts: a sourced script, a fact-check against those sources, a synthetic voice-over, original animated diagrams, burned-in captions, a cover image and a post caption. It runs on one Windows PC with free, open tools and costs nothing per video. It never uploads or posts anything.

It was built to run two faceless short-form channels, one on space shown to scale and one on how everyday mechanisms work. The first week made 14 videos, 46 to 78 seconds long, every one of them fact-checked, timed and checked frame by frame before a person reviewed it. The channel names here are neutral examples. The pictures are layout preview sheets drawn by `tiktok.preview`, one panel per beat with the cover last.

![Preview frames from the Geneva drive video: the drive wheel's pin turning a four-slot wheel, labels, a step counter, a 1896 stat card and the cover](docs/images/geneva-drive.png)

![Preview frames from the Saturn video: the rings face-on and edge-on to scale, a 28 million times stat, what the rings are made of and the cover](docs/images/saturn-rings.png)

## What it shows

- **No unsourced claims.** Every fact is a quote copied word for word from a cited page. The checker downloads each page and fails the topic if a quote is not on it, if any number on screen, in the narration or in the caption appears in no quote, or if a sentence cites nothing. Numbers worked out from quoted numbers are written as arithmetic, and the checker recomputes them.
- **A voice that is checked, not trusted.** Kokoro-82M makes the voice-over on the CPU. faster-whisper then transcribes it; at least 85% of the script's words must be heard, and the word timings drive the captions.
- **Original visuals, drawn in code.** Each scene is a parametric drawing in skia: planets and rings to scale, Natural Earth maps, and moving cutaways of escapements, Geneva drives, freewheels, zips, engines, differentials and pin-tumbler locks. No AI-generated images are used.
- **Checks on the finished file.** `verify` reads each MP4 back with ffmpeg: 1080x1920, 30 fps, H.264 and AAC, 45 to 90 seconds, and a contact sheet of frames to look at.
- **Ready for a scheduler.** `pack` writes an upload pack per channel: a checklist page for posting by hand and a JSON file of posts shaped as Buffer `createPost` inputs, with captions kept to 5 hashtags and 2,200 characters (counted in UTF-16 units, as the API counts them) and the platform's AI-generated content flag set.
- **Privacy by default.** A local, never-committed word list (your name, email and so on) is checked against every script, caption and on-screen label, and the video carries no title or author metadata.

## How a topic becomes a video

```
topic.json ─► fact-check ─► private-word check ─► Kokoro voice ─► whisper timing
           ─► 45-90 s length check ─► skia frames + captions ─► ffmpeg MP4 + cover
           ─► caption, AI-label record, manifest ─► verify ─► upload pack
```

A topic that fails a step stops there and says why; the other topics carry on.

## Tech

Python 3.12, skia-python, NumPy, Kokoro-82M through kokoro-onnx, faster-whisper, ffmpeg through imageio-ffmpeg, Natural Earth map data, and the standard library for the fact-checker. Tests use `unittest`.

| Module | Job |
| --- | --- |
| `tiktok/factcheck.py`, `tiktok/sources.py` | Fetch and cache sources, check quotes, numbers and derivations |
| `tiktok/voice.py` | Voice-over, speech-friendly number reading, transcription check |
| `tiktok/scenes_science.py`, `tiktok/bodies.py`, `tiktok/mapview.py` | Space diagrams and maps |
| `tiktok/scenes_mechanism.py` | Moving mechanism cutaways |
| `tiktok/render.py`, `tiktok/draw.py` | Frame layout, captions, cover, MP4 encoding |
| `tiktok/post.py`, `tiktok/pack.py` | Captions, AI-label record, upload packs |
| `tiktok/verify.py`, `tiktok/preview.py` | Finished-file checks and quick layout sheets |

## Running it

Setup and the full command reference are in [docs/PIPELINE.md](docs/PIPELINE.md). In short:

```
sh setup.sh                                                   # venv, voice model, map data
.venv/Scripts/python.exe -m tiktok.make --check-only accounts/*/topics/*.json
.venv/Scripts/python.exe -m tiktok.make accounts/*/topics/*.json
.venv/Scripts/python.exe -m tiktok.verify
.venv/Scripts/python.exe -m tiktok.pack
python -m unittest discover -s tests -t .
```

The example topics in `accounts/` are the real first-week scripts, with their sources.
