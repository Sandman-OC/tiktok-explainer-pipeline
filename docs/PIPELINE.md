# TikTok video pipeline

This pipeline runs on one Windows PC. It turns a topic file into a finished vertical TikTok video, 1080x1920, using only free local tools. A narrated video runs 45 to 90 seconds; a loop video runs 7 to 10 seconds with no voice. The video steps never upload or post anything; `tiktok.buffer` queues each week's batch on Buffer, which posts it to TikTok.

Each video comes with these files:

- `video.mp4`: H.264 and AAC at 30 fps, with captions burned in and no title or author metadata.
- `cover.png`: the cover image to choose on upload.
- `caption.txt`: the post caption with its hashtags. It holds at most 5 hashtags and 2,200 characters, the limits of schedulers such as Buffer: the topic's own tags first, then the account's standing tags in the order `account.json` lists them.
- `factcheck.md`: every claim, the source quote that backs it, and every number it checked.
- `ai-label.json`: whether TikTok's AI-generated content label is required, and why.
- `voiceover.wav`, `manifest.json`, `probe.json` and `contact.png`: the voice track, what was made, and the checks on the finished file.
- `layout.json`: where every word sat on every frame, so `verify` can check that no label is hidden.

## Accounts

| Folder | Account | Voice |
| --- | --- | --- |
| `accounts/space` | Space Explainer (`@your.space.handle`), space shown to scale | Kokoro `af_heart`, American English |
| `accounts/mechanisms` | Mechanism Explainer (`@your.mechanism.handle`), how everyday machines work | Kokoro `bm_george`, British English |

`account.json` holds the brand name, TikTok handle, the YouTube handle kept for later Shorts uploads, bio, voice, accent colour and standing hashtags. Its `voices` give each character that can speak a voice of its own. Each topic is one file in `topics/`. `drafts/` holds topics made for later tests, such as a sample in each style of the style test; `make` renders them the same way, but `pack` packs only `topics/`.

## Setup

Run `sh setup.sh` from Git Bash. It needs `uv` and `curl`. The script creates `.venv` with Python 3.12 and installs `requirements.txt`. It downloads the Kokoro-82M voice model (Apache 2.0) to `models/`, the Natural Earth 1:50m map layers (public domain) to `data/`, the space photographs and planet textures listed in `tiktok/imagery.py` (CC BY 4.0) to `data/imagery/`, and portable Blender 5.3.1 (GPL, checked against its SHA-256) to `tools/`. The fonts come from `C:/Windows/Fonts` (Segoe UI and Georgia).

After setup, add your own name, email address and any other private words to `private-words.txt`, one per line. That file is never committed. The pipeline refuses any script, caption or on-screen text that contains one of its lines.

## Writing a topic

A topic file lists:

- `sources`: the pages the script is based on.
- `claims`: each fact, given as a quote copied word for word from one of those pages. A second page that says the same goes under `also`, with its own `source` and `quote`.
- `min_sources` (optional): `2` makes the check refuse any claim that is not quoted from two different websites. Topics from week 3 on set it.
- `derived`: any number worked out from quoted numbers, written as arithmetic the checker recomputes.
- `beats`: each spoken sentence, the claims it rests on, and the visual scene under it.
- `hook`: a title of 3 to 6 words, shown large from the first frame. A hook too long for two lines is set a little smaller, so the title never reaches down into the diagram.
- `search_phrase`: the words people type to find this topic. The caption must start with them, and the first spoken sentence must say them.
- `format` and `seconds` (loops only): `"format": "loop"` makes a voiceless video `seconds` long, 7 to 10, whose beats carry no text.
- `opening` (`wildcard-comfyui` only): the moving shot the video opens on, a folder in `assets/anime/openings/`.
- `style` (optional): the look the video is made in, for the style test in `TEST_PLAN.md`. See Video styles below.

Every video opens on a moving scene, never a still number, and its last frames fade back into its first, so TikTok's replay runs on without a jump.

The fact-checker downloads every source page through `curl` and caches it in `cache/sources/`. It fails the topic in any of these cases:

- a quote is not on its page;
- the topic sets `min_sources` and a claim is quoted from fewer websites than that (two pages of one publisher, such as two NASA addresses, count as one);
- a number in the narration, the on-screen labels, the headline, the cover title or the caption appears in no cited quote or derivation;
- a sentence cites no claim (the closing sentence is exempt);
- the topic breaks one of the rules above on its title, search phrase, opening scene or loop length (`tiktok/rules.py`).

Write numbers that are not years with a thousands comma (`1,600`, not `1600`), so the voice reads them as quantities. Write years as plain digits. Write decimals as digits too: the voice says `97.77` as "ninety-seven point seven seven", and the caption keeps the digits.

When a site refuses automated reads, save the page in a browser and cache that copy:

```
.venv/Scripts/python.exe -m tiktok.sources <address> <saved .html file>
```

Visuals are original drawings. Science topics use to-scale diagrams of the planets and, where a place on Earth helps, a Natural Earth map. On an account whose `account.json` sets `"imagery": true`, the planets wear Solar System Scope's photographic textures over a Milky Way backdrop, and a scene can show a NASA, ESA or Webb photograph. Each video names its imagery and licence on screen under the source line, as CC BY 4.0 requires. Mechanism topics use moving cutaway diagrams of the parts. A mechanism scene of type `cutaway3d` is modelled and rendered in Blender instead, from a script in `tiktok/blender/`. Three wild-card styles use AI-generated pictures: `wildcard-comfyui` for its rooms, characters and opening shots, `wildcard-forecast` for its cut-paper backgrounds and props, and `wildcard-documentary` for its felt ones. Their diagrams, labels and numbers are drawn in code like every other video's.

### Video styles

A topic's `style` field picks its look. `tiktok/styles.py` lists the styles and the rules each one keeps, and `make` refuses a topic that breaks them.

| Style | Account | Look |
| --- | --- | --- |
| `2d` (no `style` field) | both | The original drawn diagrams. |
| `3d-studio` | Mechanism Explainer | Blender cutaways: metal parts under soft studio lights on a dark floor. |
| `3d-lowpoly` | Mechanism Explainer | The same Blender models with flat-shaded facets, matte pastel colours and one warm sun on a violet floor. |
| `flat-real-images` | Space Explainer | Drawn to-scale diagrams over real planet maps and space photographs. |
| `3d-planets` | Space Explainer | The same scenes, but each planet is rendered in Blender as a sunlit ball with a night side, wearing its real map. |
| `wildcard-anime` | both | The weekly wild card: the topic's scenes play on a screen between two chibi anime characters, who take turns to speak the narration in a speech bubble. |
| `wildcard-comfyui` | both | The same idea with artwork made on this PC in ComfyUI: a moving opening shot, then two anime adults in a library (Space Explainer) or a workshop (Mechanism Explainer), with the topic's scenes on the screen above them. |
| `wildcard-forecast` | both | The topic told as a weather forecast, by the account's own narrator with no characters: cut-paper scenes and props moved about like stop-motion, with a forecast card for each place. |
| `wildcard-arcade` | both | The topic played as an 8-bit arcade game, with no characters who speak: each fact is a level. Every dot is drawn in code. |
| `wildcard-documentary` | both | The topic told as a hushed wildlife film, by the account's own narrator: needle-felted scenes and props, with a caption for each sighting. |

- Both 3D looks come from the same model scripts. `tiktok/blender/looks.py` holds the materials, shading and lights of each look, so a new model gets both looks. A `3d-studio` or `3d-lowpoly` topic uses only `cutaway3d` scenes and `stat` figure cards, so the two looks are the only difference.
- The household models (`fridge`, `touchscreen`, `keyfob`, `kettle`, `induction`, `smokealarm`, `tappay`, `autodoor`, `barcode`, `clickpen`, `washer`, `aircon`, `wireless` and `led`) build on `tiktok/blender/kit.py`: simple parts, one palette by part role, and the render loop that moves the camera and records where each labelled part sits. Each script's opening text says what it shows, the settings a scene's `visual` can pass and the labels it offers. A model can also say where each label sits from its part (`offsets.json`) and which sounds its motion makes (`sounds.json`).
- Each household model has a fact record in `tiktok/blender/facts/`: the source quotes that back how the mechanism works, and which quotes back each labelled part, in a topic's `sources` and `claims` shape. `python -m tiktok.modelfacts` checks every quote against its page.
- For `3d-planets`, Blender renders each planet once through a whole turn, one picture per degree (`tiktok/blender/planet.py`). The pictures are cached in `cache/3d/`, and every science scene draws them in place of the flat disc, still to scale. Saturn's rings stay drawn.
- Wherever characters speak, each has its own voice, set in `account.json` under `voices`, and `make` refuses a cast that shares one. The voice should suit the character: a woman's for the women, a man's for the men. The speaker's mouth follows the sounds being spoken, and the listener's stays shut. Kokoro works out how long each sound lasts, and `tiktok/lipsync.py` reads those lengths and turns them into seven mouth shapes.
- A `wildcard-comfyui` topic also names its `opening`. Its cast is `earth` then `jupiter`, or `small-gear` then `big-gear`, the order they stand in. When the person in the opening shot is the one speaking, their mouth moves too. The artwork is kept in `assets/anime/`, so a video needs no ComfyUI. See New opening shots below.
- A wild card also sets `"wildcard": true`, and the buffer gives it no day of its own (see Posting through Buffer). An anime topic names its two characters in `cast`, left then right. A beat can name its `speaker`; otherwise the two characters take turns, beat by beat. Space Explainer's characters are `jupiter`, `earth`, `saturn`, `mars`, `moon` and `sun`. Mechanism Explainer has `small-gear` and `big-gear`. For `wildcard-anime`, all of them are original designs drawn in code in `tiktok/anime.py`, not made by an AI tool or traced. Each one's colours and props come from the thing it stands for. They are cute chibis (big heads, big eyes, small bodies in hoodies), fully clothed, and only explain the topic.
- A `wildcard-forecast` topic uses the scenes in `tiktok/scenes_forecast.py` and no others. Speeds, heights and air flow in them follow the quoted figures, and `tests/test_forecast.py` measures them in the drawings. The pictures are kept in `assets/paper/`, so a video needs no ComfyUI. See New cut-paper and felt pictures below.
- A `wildcard-arcade` topic uses only the scenes in `tiktok/scenes_arcade.py`, drawn with `tiktok/pixels.py`. Jumps last as long as they would and share one scale, and coins roll without slipping, which `tests/test_arcade.py` measures.
- A `wildcard-documentary` topic uses only the scenes in `tiktok/scenes_documentary.py`. Comet tails point away from the Sun, and laser flashes, maps and stairs follow the facts, which `tests/test_documentary.py` measures. The pictures are kept in `assets/felt/`.
- A video can end on a joke: a beat with `"kind": "joke"`. It cites no claim, but its numbers are still checked. Jokes come after the last fact, so that nobody takes one for a fact, and `make` refuses a topic that goes back to facts after one.

Sound is made in code (`tiktok/sound.py`): a soft ambient chord bed that dips under the voice, and short ticks, clacks, chimes and whooshes timed to the motion in each scene. Nothing is downloaded, so no track can draw a copyright claim. The bed fits the video's length exactly, so it also replays without a seam.

To look at a topic's scenes without making the voice or the video, draw a preview sheet. It has one panel per beat and the cover last:

```
.venv/Scripts/python.exe -m tiktok.preview accounts/mechanisms/topics/07-pin-tumbler-lock.json preview.png --at 0.5
```

`--at` picks the moment in each beat (0 to 1, or several separated by commas), and `--beats` picks beats by number. A narrated topic is laid out evenly over a minute; a loop keeps its own length.

### New opening shots

A new `wildcard-comfyui` topic can reuse an opening shot or get its own. Making one needs ComfyUI open on the same PC and `requirements-art.txt` installed in `.venv`. ComfyUI needs these models, all Apache 2.0: FLUX.2 klein 4B, Wan 2.2 image-to-video 14B and the lightx2v 4-step LoRAs. `tiktok/comfy.py` lists the file names.

Write `assets/anime/openings/<name>/shot.json` as `tiktok/artwork.py` describes, then run its three steps and look at each result before the next:

```
.venv/Scripts/python.exe -m tiktok.artwork picture <name>
.venv/Scripts/python.exe -m tiktok.artwork clip <name>
.venv/Scripts/python.exe -m tiktok.artwork mouths <name>     # only if the person in it speaks
```

### New cut-paper and felt pictures

The backgrounds and props of `wildcard-forecast` are described in words in `assets/paper/art.json`, and those of `wildcard-documentary` in `assets/felt/art.json`, each with a seed. No two pictures share a name. Add one there, then make it with ComfyUI open:

```
.venv/Scripts/python.exe -m tiktok.cutouts            # every picture that has no file yet
.venv/Scripts/python.exe -m tiktok.cutouts cow hat    # these again, after a new seed or words
```

It needs only FLUX.2 klein 4B. A prop is drawn on a green sheet and cut out by colour, so none can be green or shiny. Look at every new picture before using it.

Each job waits until ComfyUI's queue is empty and the Game mode widget holds nothing. No job of anyone else's is ever cancelled. Set `COMFYUI_URL` if ComfyUI is not at `http://127.0.0.1:8188`.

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
2. Check the topic's shape (title, search phrase, opening scene, loop length) and look for private words.
3. Synthesise the voice-over with Kokoro and transcribe it with faster-whisper. At least 85% of the script's words must be heard, and the word timings drive the captions. In an anime topic each character's lines are read in that character's voice. A loop has no voice and skips this step.
4. Check that the narration lasts 45 to 90 seconds.
5. Mix the voice with the synthesised effects and ambient bed.
6. Render the video and the cover. A Blender scene is rendered first and cached in `cache/3d/`. Every word drawn is noted in `layout.json`.
7. Write the caption, the AI-label record and the manifest.

A topic that fails a step stops there and says why. The other topics carry on.

### Game check

Rendering, encoding and speech fill every core for minutes, which can make a game on the same PC freeze. The PC's owner decides when work has to give way, with a Game mode widget in the Infinitary desktop app. So before each heavy step (the voice-over, its transcription, each Blender render, drawing a topic's frames, which covers previews and layout sweeps, rendering and encoding the video, verifying a video, and each test run) the pipeline checks whether the widget is holding work and, if so, waits. It checks again every 15 seconds and starts the step once the widget lets go, printing a line when it starts and stops holding. The check never interrupts a step that has already started.

An open game alone never holds a step: with the widget off, the pipeline works on. `tiktok/gamehold.py` only reads the widget's record of what it is holding, `%APPDATA%/infinitary/game-mode/journal.json`. If that file is missing or cannot be read, as on a PC without the widget, nothing waits. Posting through Buffer, `stats`, `report` and `pack` never wait, so scheduled posts go out on time. Set `TIKTOK_GAME_HOLD=off` to run without the check.

Besides the file checks, `verify` reads each video's `layout.json` and fails the video if, on any frame, a diagram label reaches into the rows the caption covers, or overlaps another label or the title, brand or credit. A label more than half faded counts as hidden, so two labels crossfading at a scene change are not a fault. A label drawn lower than the captions allow is raised above them, and the names of planets a zoom crowds together give way to the bigger planet's: a small planet's name moves to its other side, or fades out if there is no room there either. A video rendered before `layout.json` existed fails until it is rendered again.

## Posting through Buffer

```
# plan the schedule from the upload packs; needs no key and changes nothing
python -m tiktok.buffer sync --dry-run

# with BUFFER_API_KEY set: check earlier posts, then queue the next week
python -m tiktok.buffer sync
```

`sync` uses only the standard library and curl. It finds each account's TikTok channel on Buffer by its handle and reads back every post it queued before: whether it was sent or failed, its TikTok link, and each new reading of Buffer's metrics (views, average time watched, shares, comments, reactions). Buffer's free plan keeps metrics for 31 days, so the ledger is the lasting record. Then it uploads each verified video not yet queued and schedules it, one a day per account. Days alternate between the account's `post_slots_sydney` times, 7:30 AM and 7:30 PM Sydney time, to test which works better; once one wins, list only that one. A topic with a `post_on` date, such as a sky-event video posted 2 to 4 days before the event, goes out on that Sydney date. Each run queues at most 7 posts per account, plus one wild-card post when the style test has one, and keeps no more than 10 scheduled per channel, the limit of Buffer's free plan. When a week holds two video styles (a topic's `style` field), the days alternate between them. `TEST_PLAN.md` gives what each week of the 60-day test compares. The key goes to curl on its standard input and is never written down. The run writes `out/buffer/ledger.json`, one row per queued video, and `out/buffer/report.json`, the last run's outcome. It is safe to run again: a topic already in the ledger is never queued twice. To take back posts before they go out, list them in `out/buffer/withdraw.json` as `[{"account": ..., "topic": ..., "reason": ...}]`. The next `sync` deletes them from Buffer, marks them withdrawn in the ledger with the reason, and checks that Buffer no longer lists them. A withdrawn topic is never queued again. Its day goes to the next new topic at the same time, or stays empty if none is ready. To swap a queued video for a corrected render of the same topic, render, verify and pack it first, then list the old post with its `post_id` from the ledger as well: only that post is deleted, and the same `sync` queues the new render.

```
# read followers and each video's plays, shares, saves and length from TikTok's public pages
python -m tiktok.stats --every-hours 6

# write out/buffer/report-<date>.md from the ledger and those readings
python -m tiktok.report
```

`stats` needs no key or sign-in. It appends every reading to `out/buffer/public-stats.jsonl`. Reading every few hours lets `report` work out each video's views at 48 hours from the readings either side. The report gives, per video, views at 48 hours, the share of the video watched on average, and likes, shares and saves per 1,000 views, with the medians of rival accounts for comparison. Per account it gives followers and each posting slot's median views at 48 hours, and once a week holds more than one style, each style's median likes and saves per 1,000 views.

## Tests

```
python -m unittest discover -s tests -t .
```

The fact-check and rules tests need only the standard library. The speech and sound tests need the packages in `.venv`. The test that cuts a felt picture out needs `requirements-art.txt` and is skipped without it. `tests/test_comfy.py` talks to a stand-in server, never to ComfyUI.

## AI label

TikTok's Community Guidelines ask creators to label AI-generated or significantly edited content "that shows realistic-looking scenes or people". Most of these videos show drawn diagrams, drawn maps, drawn anime characters, Blender renders and real space photographs, none made by AI. The `wildcard-comfyui` videos show anime rooms and characters made by AI, and the `wildcard-forecast` and `wildcard-documentary` videos show cut-paper and felt scenes made by AI, which `ai-label.json` says. The narration is a synthetic voice, which TikTok's help page asks to label, so every post switches on TikTok's AI-generated content setting. The voiceless loops keep it on too, so every post is marked the same way. It costs nothing. `ai-label.json` records this for each video, with its style and any characters, and the upload packs carry it as the AI flag.
