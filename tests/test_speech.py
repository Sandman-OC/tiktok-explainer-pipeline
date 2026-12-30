"""The voice-over must say the script's numbers the way a listener expects:
years as years, money with its currency after the amount, decimals with the
word "point" and then each digit. (The voice is the free Kokoro model, whose
phonemizer reads bare symbols and four-digit numbers literally, and takes the
point in 3.6 for the end of a sentence.)"""
import unittest

try:
    from kokoro_onnx.tokenizer import Tokenizer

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
                         "In eighteen sixty-seven, the US paid 7 point 2 million dollars.")
        self.assertEqual(speakable("about 384,400 kilometres"), "about 384400 kilometres")
        self.assertEqual(speakable("tilted 23°"), "tilted 23 degrees")

    def test_quantities_with_commas_are_not_years(self):
        self.assertEqual(speakable("12,756 kilometres"), "12756 kilometres")
        self.assertEqual(speakable("1,738 km"), "1738 kilometres")

    def test_decimals_sound_as_a_person_says_them(self):
        """Compares the sounds the voice is given, in both narrators'
        languages: videos went out saying "one, three million Earths"."""
        sounds = Tokenizer().phonemize
        for written, said in {
            "It takes 3.6 hours.": "It takes three point six hours.",
            "1.3 million Earths": "one point three million Earths",
            "tilted by 97.77 degrees": "tilted by ninety seven point seven seven degrees",
            "at 0.72 of Earth's distance": "at zero point seven two of Earth's distance",
            "at about 2.45 gigahertz.": "at about two point four five gigahertz.",
            "30.07 times farther out": "thirty point zero seven times farther out",
            "Our Sun is about 4.6 billion.": "Our Sun is about four point six billion.",
        }.items():
            for lang in ("en-us", "en-gb"):
                with self.subTest(written, lang=lang):
                    self.assertEqual(sounds(speakable(written), lang), sounds(said, lang))


if __name__ == "__main__":
    unittest.main()
