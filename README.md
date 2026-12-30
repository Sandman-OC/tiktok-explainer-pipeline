# Fact-checked explainer video pipeline

A local pipeline that turns a short topic file into a finished vertical explainer video for TikTok, Reels or YouTube Shorts: a sourced script, a fact-check against those sources, a synthetic voice-over, original animated diagrams, sound effects made in code, burned-in captions, a cover image and a post caption. It runs on one Windows PC with free, open tools and costs nothing per video. Making a video uploads nothing; a separate command, `tiktok.buffer`, sends each week's finished videos to Buffer, which posts them to TikTok.

It was built to run two faceless short-form channels, one on space shown to scale and one on how everyday mechanisms work. The first week made 14 videos, 46 to 78 seconds long, every one of them fact-checked, timed and checked frame by frame before a person reviewed it. From the second week the pipeline also applies what short-form research found works in these niches: a short title on screen from the first frame, motion from the first frame, captions that open with the words people search, an ending that runs straight back into the start, and a 7 to 10 second voiceless loop format. The channel names here are neutral examples. The pictures are layout preview sheets drawn by `tiktok.preview`, one panel per beat with the cover last.

![Preview frames from the microwave oven video: spinning water molecules, the oven's metal box, heat reaching the outer centimetre of the food, the labelled oven and the cover](docs/images/microwave-oven.png)

![Preview frames from the Saturn video over real planet imagery: the rings face-on and edge-on, what the rings are made of, Saturn beside Earth, Saturn floating in water and the cover](docs/images/saturn-rings.png)

## What it shows

- **No unsourced claims.** Every fact is a quote copied word for word from a cited page. The checker downloads each page and fails the topic if a quote is not on it, if any number on screen, in the narration or in the caption appears in no quote, or if a sentence cites nothing. Numbers worked out from quoted numbers are written as arithmetic, and the checker recomputes them.
- **A voice that is checked, not trusted.** Kokoro-82M makes the voice-over on the CPU. faster-whisper then transcribes it; at least 85% of the script's words must be heard, and the word timings drive the captions.
- **Original visuals, drawn in code.** Each scene is a parametric drawing in skia: planets and rings to scale, Natural Earth maps, and moving cutaways of escapements, Geneva drives, freewheels, zips, engines, differentials, locks, noise-cancelling headphones, seatbelt reels, wiper linkages, lift safety brakes and float valves. A scene can instead be modelled and rendered in Blender, headless. Space scenes can use real NASA, ESA and Webb photographs and Solar System Scope planet textures, with their CC BY 4.0 credit drawn on screen. Three wild-card looks use AI-generated pictures, made on the same PC in ComfyUI: the anime rooms, characters and opening shots of `wildcard-comfyui`, the cut-paper backgrounds and props of `wildcard-forecast`, and the felt ones of `wildcard-documentary`. Their diagrams, labels and numbers are drawn in code like every other video's.
- **Sound with no licence to clear.** An ambient chord bed and ticks, clacks and chimes timed to the motion are synthesised from sine waves and noise, so nothing can draw a copyright claim. The bed fits the video's length exactly, so the replay has no seam.
- **Shape rules from research.** `rules.py` fails a topic whose on-screen title is not 3 to 6 words, whose caption or first sentence does not open with its search phrase, whose first scene is a still, or whose loop is not 7 to 10 seconds.
- **Checks on the finished file.** `verify` reads each MP4 back with ffmpeg: 1080x1920, 30 fps, H.264 and AAC, 45 to 90 seconds (7 to 10 for a loop), that the last frame leads back into the first, and a contact sheet of frames to look at.
- **Ready for a scheduler.** `pack` writes an upload pack per channel: a checklist page for posting by hand and a JSON file of posts shaped as Buffer `createPost` inputs, with captions kept to 5 hashtags and 2,200 characters (counted in UTF-16 units, as the API counts them) and the platform's AI-generated content flag set. `buffer` uploads the videos that passed `verify`, schedules the next week of posts, and reads back whether each went out and how it did.
- **Privacy by default.** A local, never-committed word list (your name, email and so on) is checked against every script, caption and on-screen label, and the video carries no title or author metadata.

## How a topic becomes a video

```
topic.json ─► fact-check ─► shape rules + private-word check ─► Kokoro voice ─► whisper timing
           ─► 45-90 s length check ─► synthesised sound mix
           ─► skia frames (+ Blender renders) + captions ─► ffmpeg MP4 + cover
           ─► caption, AI-label record, manifest ─► verify ─► upload pack
```

A topic that fails a step stops there and says why; the other topics carry on.

## Tech

Python 3.12, skia-python, NumPy, Kokoro-82M through kokoro-onnx, faster-whisper, ffmpeg through imageio-ffmpeg, Natural Earth map data, Blender 5.3 for 3D scenes, ComfyUI with FLUX.2 klein and Wan 2.2 for the wild cards' artwork, and the standard library for the fact-checker. Tests use `unittest`.

| Module | Job |
| --- | --- |
| `tiktok/factcheck.py`, `tiktok/sources.py` | Fetch and cache sources, check quotes, numbers and derivations |
| `tiktok/voice.py` | Voice-over, speech-friendly number reading, transcription check |
| `tiktok/scenes_science.py`, `tiktok/bodies.py`, `tiktok/mapview.py` | Space diagrams and maps |
| `tiktok/scenes_mechanism.py`, `tiktok/scenes_household.py` | Moving mechanism cutaways |
| `tiktok/cutaway3d.py`, `tiktok/blender/` | Blender 3D scenes, rendered headless and cached |
| `tiktok/anime_art.py`, `tiktok/artwork.py`, `tiktok/comfy.py` | The ComfyUI wild card: its videos, and the tool that makes its artwork |
| `tiktok/scenes_forecast.py`, `tiktok/scenes_documentary.py`, `tiktok/paper.py`, `tiktok/cutouts.py` | The cut-paper and felt wild cards: their scenes, the code that moves them, and the tool that makes their pictures |
| `tiktok/scenes_arcade.py`, `tiktok/pixels.py` | The arcade-game wild card, drawn dot by dot |
| `tiktok/imagery.py` | Space photographs and planet textures with their credits |
| `tiktok/sound.py` | Synthesised ambient bed and effects |
| `tiktok/rules.py` | Title, search-phrase, opening and loop-length rules |
| `tiktok/render.py`, `tiktok/draw.py` | Frame layout, captions, cover, MP4 encoding |
| `tiktok/post.py`, `tiktok/pack.py` | Captions, AI-label record, upload packs |
| `tiktok/buffer.py` | Uploading, scheduling and reading back posts through Buffer |
| `tiktok/verify.py`, `tiktok/preview.py` | Finished-file checks and quick layout sheets |

## Running it

Setup and the full command reference are in [docs/PIPELINE.md](docs/PIPELINE.md). In short:

```
sh setup.sh                                                   # venv, voice model, map data, imagery, Blender
.venv/Scripts/python.exe -m tiktok.make --check-only accounts/*/topics/*.json
.venv/Scripts/python.exe -m tiktok.make accounts/*/topics/*.json
.venv/Scripts/python.exe -m tiktok.verify
.venv/Scripts/python.exe -m tiktok.pack
python -m unittest discover -s tests -t .
```

The example topics in `accounts/` are the real scripts of the first three weeks, with their sources; `drafts/` holds loop, 3D and anime versions for later tests.
