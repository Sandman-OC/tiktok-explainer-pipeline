"""When each sound of a line is spoken, and the mouth shape it needs.

    KokoroTimed().say(...)   a line, with the time of every sound
    mouths(...)              the speaker's mouth on every video frame

Kokoro works out how long each sound lasts before it speaks, but its ONNX file
does not hand those lengths out, so they are read from a copy that does.
"""
import numpy as np

from .config import CACHE, FPS, MODELS, SAMPLE_RATE

LENGTHS = "/encoder/Clip_output_0"
UNIT = 600             # samples per step of Kokoro's length predictor
PAUSE = ".,;:!?—…"
LEAD = 0.08            # seconds a mouth moves ahead of its sound
HOLD = 2               # video frames a shape stays, at least
QUIET = 0.003          # loudness below which the voice cannot be heard, in a finished voice-over
BREATH = 0.12          # seconds of silence between two words that shut the mouth
END_PAD = 0.08         # seconds each line is kept after its last loud sample

SHAPE = {}
for _shape, _sounds in {
    "shut": "mbp", "bite": "fv", "open": "aɑæʌI", "round": "oɔɒOQW", "pucker": "uʊwʃʒɹrʧʤ",
    "wide": "iɪeɛszᵻAY", "small": "əɐɚɜɘktdnlɡgŋhjðθɾʔxcqyT",
}.items():
    SHAPE.update({s: _shape for s in _sounds})
SHAPES = ("shut", "small", "wide", "open", "round", "pucker", "bite")


def _timed_model():
    """A copy of Kokoro's file that also returns the sound lengths.

    Two protobuf messages written one after the other read as one merged
    message, so a second ModelProto holding only the extra graph output
    (fields 7, 12 and 1) adds it without needing the onnx package."""
    path, source = CACHE / "kokoro-timed.onnx", MODELS / "kokoro-v1.0.onnx"
    extra = LENGTHS.encode()
    for tag in (0x0A, 0x62, 0x3A):
        extra = bytes([tag, len(extra)]) + extra
    if not path.exists() or path.stat().st_size != source.stat().st_size + len(extra):
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        part.write_bytes(source.read_bytes() + extra)
        part.replace(path)
    return path


class KokoroTimed:
    def __init__(self):
        import onnxruntime as rt
        from kokoro_onnx import Kokoro
        self.tts = Kokoro(str(MODELS / "kokoro-v1.0.onnx"), str(MODELS / "voices-v1.0.bin"))
        self.run = rt.InferenceSession(str(_timed_model()), providers=["CPUExecutionProvider"])

    def say(self, text, who, lang):
        """The line's samples, and its sounds as [(sound, start, end)] in seconds."""
        vocab = self.tts.tokenizer.vocab
        phonemes = [p for p in self.tts.tokenizer.phonemize(text, lang) if p in vocab]
        ids = self.tts.tokenizer.tokenize("".join(phonemes))
        if len(ids) != len(phonemes) or len(ids) >= 510:
            raise ValueError(f"Kokoro cannot time this line: {text!r}")
        audio, lengths = self.run.run(["audio", LENGTHS], {
            "tokens": [[0, *ids, 0]], "style": self.tts.get_voice_style(who)[len(ids)],
            "speed": np.ones(1, np.float32)})
        audio, lengths = np.asarray(audio, np.float32).ravel(), np.asarray(lengths).ravel()
        if abs(len(audio) - lengths.sum() * UNIT) > UNIT:
            raise ValueError("Kokoro's sound lengths do not add up to its audio")
        edges = np.concatenate([[0], np.cumsum(lengths)]) * UNIT / SAMPLE_RATE
        return audio, [(p, float(edges[k + 1]), float(edges[k + 2])) for k, p in enumerate(phonemes)]


def frames(total):
    return int(np.ceil(total * FPS)) + 1


def shapes(sounds, total):
    """The mouth shape on every video frame."""
    runs = []
    for k, (p, s, e) in enumerate(sounds):
        if p == "ː" and runs:
            runs[-1][2] = e
        elif p in "ˈˌ":                 # a stress mark's time belongs to the sound after it
            nxt = next((q for q, *_ in sounds[k + 1:] if q in SHAPE), None)
            runs.append([SHAPE.get(nxt, "small"), s, e])
        elif p in SHAPE:
            runs.append([SHAPE[p], s, e])
        elif p in PAUSE or p == " ":
            if e - s >= BREATH or p in PAUSE:
                runs.append(["shut", s, e])
            elif runs:
                runs[-1][2] = e
    out = ["shut"] * frames(total)
    for shape, s, e in runs:
        for k in range(int(round((s - LEAD) * FPS)), int(round((e - LEAD) * FPS))):
            if 0 <= k < len(out):
                out[k] = shape
    # A lip closure is shorter than a frame at times, and it is the one shape a
    # viewer misses, so each keeps two frames.
    for shape, s, e in runs:
        if shape in ("shut", "bite"):
            mid = int(round(((s + e) / 2 - LEAD) * FPS))
            for k in (mid - 1, mid):
                if 0 <= k < len(out):
                    out[k] = shape
    k = 0
    while k < len(out):
        j = k
        while j < len(out) and out[j] == out[k]:
            j += 1
        if j - k < HOLD and out[k] not in ("shut", "bite") and k:
            out[k:j] = [out[k - 1]] * (j - k)
        k = j
    return out


def mouths(sounds, spans, total, voiced):
    """One list of mouth shapes per line, one shape per video frame.

    Kokoro gives the sound before a pause, and the last one of a line, most of
    the silence after it, so each is cut where the voice stops being heard. It
    also takes breaths between words where nothing is written; one long enough
    to see is cut the same way."""
    step = SAMPLE_RATE // 50
    n = len(voiced) // step
    loud = np.sqrt(np.mean(np.square(voiced[:n * step].reshape(n, step)), axis=1)) > QUIET
    out = []
    for line, (_, end) in zip(sounds, spans):
        end -= END_PAD
        line, cut = [(p, s, min(e, end)) for p, s, e in line if s < end], []
        for k, (p, s, e) in enumerate(line):
            stop = e
            if p not in PAUSE and p != " " and (k == len(line) - 1 or line[k + 1][0] in PAUSE + " "):
                heard = np.nonzero(loud[int(s * 50):int(np.ceil(e * 50))])[0]
                stop = min(e, max(s + 0.08, (int(s * 50) + heard[-1] + 1) / 50 if len(heard) else 0))
                if k < len(line) - 1 and line[k + 1][0] == " " and e - stop < BREATH:
                    stop = e
            cut.append((p, s, stop))
            if stop < e:
                cut.append((",", stop, e))
        out.append(shapes(cut, total))
    return out
