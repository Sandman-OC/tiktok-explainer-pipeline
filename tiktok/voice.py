"""Voice-over with Kokoro-82M on this PC, and word timings for the captions.

Each beat is spoken separately so a scene starts exactly when its sentence
does. Word times come from transcribing the finished voice-over with Whisper
and matching it to the script; the same match tells us the voice really said
the script.
"""
import difflib
import re

import numpy as np
import soundfile as sf

from . import gamehold, lipsync
from .config import MODELS, SAMPLE_RATE

GAP = 0.30        # silence between beats, seconds
LEAD_IN = 0.25    # silence before the first word
TAIL = 1.2        # silence after the last word, so the outro is not cut
LINE_LEVEL = 0.09 # loudness each character's line is brought to, so no voice is louder than another

_ONES = ["", "one", "two", "three", "four", "five", "six", "seven", "eight",
         "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
         "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy",
         "eighty", "ninety"]


def _two(n: int) -> str:
    if n < 20:
        return _ONES[n]
    return _TENS[n // 10] + ("-" + _ONES[n % 10] if n % 10 else "")


def year_words(y: int) -> str:
    """1867 -> eighteen sixty-seven, 1500 -> fifteen hundred,
    1906 -> nineteen oh six, 2011 -> twenty eleven, 2000 -> two thousand."""
    hi, lo = divmod(y, 100)
    if y == 2000:
        return "two thousand"
    if 2001 <= y <= 2009:
        return "two thousand " + _ONES[lo]
    if lo == 0:
        return _two(hi) + " hundred"
    if lo < 10:
        return _two(hi) + " oh " + _ONES[lo]
    return _two(hi) + " " + _two(lo)


def speakable(text: str) -> str:
    """Rewrite symbols the phonemizer reads badly; the captions keep the
    original text."""
    t = re.sub(r"\$(\d[\d,.]*)\s*(million|billion|thousand)?",
               lambda m: f"{m.group(1)} {m.group(2) + ' ' if m.group(2) else ''}dollars", text)
    # A bare four-digit number is read as a year, so scripts write other
    # quantities with a thousands comma (1,300).
    t = re.sub(r"(?<![\d,.])(1[0-9]\d\d|20[0-2]\d)(?![\d%]|,\d|\.\d)",
               lambda m: year_words(int(m.group(1))), t)
    t = re.sub(r"(\d),(\d{3})", r"\1\2", t)
    t = re.sub(r"(\d),(\d{3})", r"\1\2", t)
    # The phonemizer takes any full stop for the end of a sentence, so 3.6 came
    # out as "three, six" and 97.77 as "ninety-seven, seventy-seven".
    t = re.sub(r" ?\.(\d+)", lambda m: " point " + " ".join(m.group(1)), t)
    t = t.replace("%", " percent").replace("°", " degrees")
    t = re.sub(r"\bkm\b", "kilometres", t)
    return t


class Voice:
    def __init__(self, voice: str, lang: str, speed: float = 1.0):
        from kokoro_onnx import Kokoro
        self.tts = Kokoro(str(MODELS / "kokoro-v1.0.onnx"), str(MODELS / "voices-v1.0.bin"))
        self.voice, self.lang, self.speed = voice, lang, speed

    def speak(self, text: str) -> np.ndarray:
        samples, sr = self.tts.create(speakable(text), voice=self.voice,
                                      speed=self.speed, lang=self.lang)
        assert sr == SAMPLE_RATE, sr
        return np.asarray(samples, dtype=np.float32)


def build_voiceover(beats, voice: Voice, wav_path):
    """Speak every beat, join them with short gaps, write the WAV and
    return [(start, end)] per beat in seconds."""
    gamehold.wait_while_held("voice-over")
    spans, full = _join([_trim(voice.speak(beat["text"]))[0] for beat in beats])
    sf.write(str(wav_path), full, SAMPLE_RATE, subtype="PCM_16")
    return spans, len(full) / SAMPLE_RATE


def _trim(audio):
    """The line without the silence Kokoro pads it with, so gaps are ours, and
    the seconds cut from its start."""
    loud = np.nonzero(np.abs(audio) > 0.01)[0]
    if not len(loud):
        return audio, 0.0
    a = max(0, loud[0] - int(0.03 * SAMPLE_RATE))
    return audio[a: loud[-1] + int(lipsync.END_PAD * SAMPLE_RATE)], a / SAMPLE_RATE


def _join(lines):
    """The lines with short gaps between them, and [(start, end)] per line."""
    sr = SAMPLE_RATE
    parts = [np.zeros(int(LEAD_IN * sr), np.float32)]
    spans, t = [], LEAD_IN
    for audio in lines:
        dur = len(audio) / sr
        spans.append((t, t + dur))
        parts += [audio, np.zeros(int(GAP * sr), np.float32)]
        t += dur + GAP
    parts.append(np.zeros(int(TAIL * sr), np.float32))
    full = np.concatenate(parts)
    peak = float(np.max(np.abs(full))) or 1.0
    return spans, full * (0.89 / peak)  # about -1 dBFS peak, never clipped


def build_cast_voiceover(topic, account, wav_path, reader=None):
    """Speak every beat in its character's own voice and write the WAV.

    Returns [(start, end)] per beat in seconds, the length, and (who, mouth
    shape) for every video frame, ("", "shut") while nobody speaks."""
    from .anime import speaker_of
    gamehold.wait_while_held("voice-over")
    reader = reader or lipsync.KokoroTimed()
    speakers = [speaker_of(topic, i) for i in range(len(topic["beats"]))]
    lines, sounds = [], []
    for who, beat in zip(speakers, topic["beats"]):
        audio, said = reader.say(speakable(beat["text"]), account["voices"][who], account["lang"])
        audio, cut = _trim(audio)
        voiced = audio[np.abs(audio) > 0.01]
        lines.append(audio * LINE_LEVEL / float(np.sqrt(np.mean(np.square(voiced)))))
        sounds.append([(p, max(0.0, s - cut), max(0.0, e - cut)) for p, s, e in said])
    spans, full = _join(lines)
    total = len(full) / SAMPLE_RATE
    sf.write(str(wav_path), full, SAMPLE_RATE, subtype="PCM_16")
    placed = [[(p, a + s, a + e) for p, s, e in line] for line, (a, _) in zip(sounds, spans)]
    speaking = [("", "shut")] * lipsync.frames(total)
    for who, line in zip(speakers, lipsync.mouths(placed, spans, total, full)):
        for k, shape in enumerate(line):
            if shape != "shut":
                speaking[k] = (who, shape)
    return spans, total, speaking


def _tok(w: str) -> str:
    return re.sub(r"[^a-z0-9.]", "", w.lower().replace(",", "")).strip(".")


_whisper = None


def transcribe(wav_path):
    global _whisper
    gamehold.wait_while_held("transcription")
    from faster_whisper import WhisperModel
    if _whisper is None:
        _whisper = WhisperModel("base.en", device="cpu", compute_type="int8",
                                download_root=str(MODELS / "whisper"))
    # faster-whisper 1.2 opens files with an argument PyAV 19 no longer takes,
    # so hand it 16 kHz samples instead of a path.
    audio, rate = sf.read(str(wav_path), dtype="float32")
    n = int(len(audio) * 16000 / rate)
    audio = np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio).astype(np.float32)
    segments, _ = _whisper.transcribe(audio, word_timestamps=True,
                                      beam_size=5, vad_filter=False)
    return [(w.word.strip(), w.start, w.end) for s in segments for w in s.words]


def align_words(beats, spans, heard):
    """Give each script word a start and end time.

    Words Whisper heard and matched get its times; the rest are spread over
    the gap between matched neighbours inside the same beat. Returns the word
    list and the share of script words that were matched."""
    words = []
    for bi, beat in enumerate(beats):
        for w in beat["text"].split():
            words.append({"w": w, "beat": bi})
    script = [_tok(x["w"]) for x in words]
    said = [_tok(h[0]) for h in heard]
    sm = difflib.SequenceMatcher(a=script, b=said, autojunk=False)
    matched = 0
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            words[a + k]["start"], words[a + k]["end"] = heard[b + k][1], heard[b + k][2]
            matched += 1
    for bi, (s0, s1) in enumerate(spans):
        idx = [i for i, x in enumerate(words) if x["beat"] == bi]
        # Clamp matched times into their beat; Whisper can drift at edges.
        for i in idx:
            if "start" in words[i]:
                words[i]["start"] = min(max(words[i]["start"], s0), s1)
                words[i]["end"] = min(max(words[i]["end"], words[i]["start"]), s1)
        k = 0
        while k < len(idx):
            if "start" in words[idx[k]]:
                k += 1
                continue
            j = k
            while j < len(idx) and "start" not in words[idx[j]]:
                j += 1
            left = words[idx[k - 1]]["end"] if k > 0 else s0
            right = words[idx[j]]["start"] if j < len(idx) else s1
            run = idx[k:j]
            weights = [max(1, len(words[i]["w"])) for i in run]
            total, acc = sum(weights), left
            for i, wt in zip(run, weights):
                d = (right - left) * wt / total
                words[i]["start"], words[i]["end"] = acc, acc + d
                acc += d
            k = j
    return words, matched / max(1, len(words))
