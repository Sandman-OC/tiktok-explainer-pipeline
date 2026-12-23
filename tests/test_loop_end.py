"""Every video ends on its first frame, so TikTok's replay runs on without a
jump. This encodes a real loop draft and reads the finished file back: the
fade to the first frame must survive encoding, last frame included."""
import json
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

from tiktok import render, verify
from tiktok.config import ACCOUNTS, FPS, SAMPLE_RATE


class LoopEnd(unittest.TestCase):
    def test_finished_file_keeps_every_frame_and_ends_on_the_first(self):
        account = json.loads((ACCOUNTS / "mechanisms/account.json").read_text(encoding="utf-8"))
        topic = json.loads((ACCOUNTS / "mechanisms/drafts/hammer-drill-loop.json")
                           .read_text(encoding="utf-8"))
        # A voice track ending part-way through the last frame, as a real
        # voice-over does: 47.75 s of voice made 1,433 frames and lost the last.
        total = topic["seconds"] - 0.4 / FPS
        with tempfile.TemporaryDirectory() as tmp:
            wav, video = Path(tmp) / "a.wav", Path(tmp) / "v.mp4"
            sf.write(str(wav), np.zeros(int(total * SAMPLE_RATE), np.float32), SAMPLE_RATE)
            frames = render.render_video(video, wav, total, topic["beats"], [(0.0, total)], [],
                                         {"kind": account["kind"]}, topic, account)
            self.assertEqual(frames, math.ceil(total * FPS))
            self.assertEqual(len(verify._grey(["-i", str(video)])), frames)
            self.assertLess(verify.loop_seam(video), verify.SEAM_LIMIT)


if __name__ == "__main__":
    unittest.main()
