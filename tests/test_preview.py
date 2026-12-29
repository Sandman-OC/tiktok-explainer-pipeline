"""A preview is where labels are checked before a render, so it must show the
moments the video will. An 8 second loop was once previewed as if it ran for
a minute, and its machine turned at an eighth of its speed."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tiktok import preview, render
from tiktok.config import ACCOUNTS


class Preview(unittest.TestCase):
    def test_a_loop_is_previewed_at_its_own_length(self):
        topic = ACCOUNTS / "mechanisms/topics/18-hammer-drill.json"      # 8 seconds long
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(render, "frame", wraps=render.frame) as frame:
            preview.main([str(topic), str(Path(tmp) / "sheet.png"), "--at", "0.5"])
        halfway = frame.call_args_list[0].args[1]
        self.assertAlmostEqual(halfway, 4.0, delta=0.2)


if __name__ == "__main__":
    unittest.main()
