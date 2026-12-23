# TikTok video pipeline

This pipeline runs on one Windows PC. It turns a topic file into a finished vertical TikTok video, 1080x1920 and 45 to 90 seconds long, using only free local tools. It never uploads or posts anything. A person uploads each week's batch on TikTok's website.

Each video comes with these files:

- `video.mp4`: H.264 and AAC at 30 fps, with captions burned in and no title or author metadata.
- `cover.png`: the cover image to choose on upload.
- `caption.txt`: the post caption with its hashtags. It holds at most 5 hashtags and 2,200 characters, the limits of schedulers such as Buffer: the topic's own tags first, then the account's standing tags in the order `account.json` lists them.
- `factcheck.md`: every claim, the source quote that backs it, and every number it checked.
- `ai-label.json`: whether TikTok's AI-generated content label is required, and why.
- `voiceover.wav`, `manifest.json`, `probe.json` and `contact.png`: the voice track, what was made, and the checks on the finished file.

## Accounts

| Folder | Account | Voice |
| --- | --- | --- |
| `accounts/space` | Space Explainer (`@your.space.handle`), space shown to scale | Kokoro `af_heart`, American English |
| `accounts/mechanisms` | Mechanism Explainer (`@your.mechanism.handle`), how everyday machines work | Kokoro `bm_george`, British English |

`account.json` holds the brand name, TikTok handle, the YouTube handle kept for later Shorts uploads, bio, voice, accent colour and standing hashtags. Each topic is one file in `topics/`.

## Setup

Run `sh setup.sh` from Git Bash. It needs `uv` and `curl`. The script creates `.venv` with Python 3.12 and installs `requirements.txt`. It downloads the Kokoro-82M voice model (Apache 2.0) to `models/` and the Natural Earth 1:50m map layers (public domain) to `data/`. The fonts come from `C:/Windows/Fonts` (Segoe UI and Georgia).

After setup, add your own name, email address and any other private words to `private-words.txt`, one per line. That file is never committed. The pipeline refuses any script, caption or on-screen text that contains one of its lines.

## Writing a topic

A topic file lists:

- `sources`: the pages the script is based on.
- `claims`: each fact, given as a quote copied word for word from one of those pages.
- `derived`: any number worked out from quoted numbers, written as arithmetic the checker recomputes.
- `beats`: each spoken sentence, the claims it rests on, and the visual scene under it.

The fact-checker downloads every source page through `curl` and caches it in `cache/sources/`. It fails the topic in any of these cases:

- a quote is not on its page;
- a number in the narration, the on-screen labels, the headline, the cover title or the caption appears in no cited quote or derivation;
- a sentence cites no claim (the closing sentence is exempt).

Write numbers that are not years with a thousands comma (`1,600`, not `1600`), so the voice reads them as quantities. Write years as plain digits.

When a site refuses automated reads, save the page in a browser and cache that copy:

```
.venv/Scripts/python.exe -m tiktok.sources <address> <saved .html file>
```

Visuals are original drawings. Science topics use to-scale diagrams of the planets and, where a place on Earth helps, a Natural Earth map. Mechanism topics use moving cutaway diagrams of the parts. No scene uses AI-generated images.

To look at a topic's scenes without making the voice or the video, draw a preview sheet. It has one panel per beat and the cover last:

```
.venv/Scripts/python.exe -m tiktok.preview accounts/mechanisms/topics/02-geneva-drive.json preview.png --at 0.5
```

`--at` picks the moment in each beat (0 to 1, or several separated by commas), and `--beats` picks beats by number.

## Making a week

```
# check every script against its sources without rendering
.venv/Scripts/python.exe -m tiktok.make --check-only accounts/*/topics/*.json

# make the videos into out/<account>/<topic>/
.venv/Scripts/python.exe -m tiktok.make accounts/*/topics/*.json

# check the finished files and write contact sheets
.venv/Scripts/python.exe -m tiktok.verify

# write out/<account>/upload-pack.md: profile settings, and each video's files and caption
.venv/Scripts/python.exe -m tiktok.pack
```

`upload-pack.json` holds the same posts shaped for Buffer's API. Each post has the video file, the caption with its hashtags, and TikTok's AI-generated flag, in the shape of the input of Buffer's `createPost` mutation. Before sending one, upload its video to Buffer and fill in the returned asset id and the TikTok channel's Buffer id. Buffer cannot set a separate cover picture, so `cover.png` is for uploads made on TikTok's website.

For each topic, `make` runs these steps in order:

1. Fact-check the script.
2. Check for private words.
3. Synthesise the voice-over with Kokoro.
4. Transcribe the voice-over with faster-whisper. At least 85% of the script's words must be heard, and the word timings drive the captions.
5. Check that the length is 45 to 90 seconds.
6. Render the video and the cover.
7. Write the caption, the AI-label record and the manifest.

A topic that fails a step stops there and says why. The other topics carry on.

## Tests

```
python -m unittest discover -s tests -t .
```

The fact-check tests need only the standard library. The speech tests need the packages in `.venv`.

## AI label

TikTok's Community Guidelines ask creators to label AI-generated or significantly edited content "that shows realistic-looking scenes or people". These videos show only drawn diagrams and drawn maps, but the narration is a synthetic voice, so every post switches on TikTok's AI-generated content setting anyway. It costs nothing. `ai-label.json` records this for each video, and the upload packs carry it as the AI flag.
