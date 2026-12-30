"""Paths, frame geometry and the TikTok layout every renderer shares."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACCOUNTS = ROOT / "accounts"
MODELS = ROOT / "models"
DATA = ROOT / "data"
CACHE = ROOT / "cache"
OUT = ROOT / "out"
ANIME_ART = ROOT / "assets" / "anime"
PAPER_ART = ROOT / "assets" / "paper"
FELT_ART = ROOT / "assets" / "felt"
PRIVATE_WORDS = ROOT / "private-words.txt"

W, H = 1080, 1920
FPS = 30
SAMPLE_RATE = 24000  # Kokoro's output rate

MIN_SECONDS, MAX_SECONDS = 45.0, 90.0

# TikTok draws its own buttons down the right edge and the username and
# caption across the bottom. Everything we need a viewer to read stays inside
# this box so the app's overlay never covers it.
SAFE_LEFT, SAFE_RIGHT = 60, 920
SAFE_TOP, SAFE_BOTTOM = 190, 1480

HEADLINE_Y = 250          # top line of the headline block
STAGE_TOP, STAGE_BOTTOM = 470, 1230
CAPTION_Y = 1330          # centre line of the burned-in captions
# The lowest pixel row a diagram label may reach. A one-line caption's tallest
# letters and their outline start about 64 px above CAPTION_Y, so this keeps a
# clear band between the two; verify checks the rarer two-line captions.
LABEL_FLOOR = CAPTION_Y - 80
CREDIT_Y = 1455           # source credit, just above TikTok's caption area

FONT_DIR = Path("C:/Windows/Fonts")
FONTS = {
    "black": FONT_DIR / "seguibl.ttf",
    "bold": FONT_DIR / "segoeuib.ttf",
    "semibold": FONT_DIR / "seguisb.ttf",
    "serif_bold": FONT_DIR / "georgiab.ttf",
}
