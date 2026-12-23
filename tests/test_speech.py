"""The voice-over must say the script's numbers the way a listener expects:
years as years, money with its currency after the amount. (The voice is the
free Kokoro model, whose phonemizer reads bare symbols and four-digit numbers
literally.)"""
import unittest

try:
    from tiktok.voice import speakable, year_words
except ImportError as e:  # voice.py needs numpy and soundfile from the pipeline's venv
    raise unittest.SkipTest(f"pipeline packages not installed: {e}")


class Speech(unittest.TestCase):
    def test_years(self):
        self.assertEqual(year_words(1867), "eighteen sixty-seven")
        self.assertEqual(year_words(1500), "fifteen hundred")
        self.assertEqual(year_words(1906), "nineteen oh six")
        self.assertEqual(year_words(2011), "twenty eleven")
        self.assertEqual(year_words(2000), "two thousand")

    def test_script_sentences(self):
        self.assertEqual(speakable("In 1867, the US paid $7.2 million."),
                         "In eighteen sixty-seven, the US paid 7.2 million dollars.")
        self.assertEqual(speakable("about 384,400 kilometres"), "about 384400 kilometres")
        self.assertEqual(speakable("tilted 97.77°"), "tilted 97.77 degrees")

    def test_quantities_with_commas_are_not_years(self):
        self.assertEqual(speakable("12,756 kilometres"), "12756 kilometres")
        self.assertEqual(speakable("1,738 km"), "1738 kilometres")


if __name__ == "__main__":
    unittest.main()
