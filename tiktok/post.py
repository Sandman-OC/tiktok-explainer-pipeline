"""What goes beside the video: the post caption with hashtags, the AI-label
record, and the check that no private words reach any of it."""
import re
from datetime import date

from .config import PRIVATE_WORDS

# A scheduler such as Buffer may post these captions, so they keep to its
# limits, which are tighter than TikTok's own.
CAPTION_LIMIT = 2200
HASHTAG_LIMIT = 5

# TikTok's Community Guidelines, "Edited Media and AI-Generated Content",
# released 25 Aug 2026 and in force from 24 Sep 2026.
AI_RULE = ("we require creators to label AI-generated or significantly edited "
           "content that shows realistic-looking scenes or people")
AI_RULE_URL = "https://www.tiktok.com/community-guidelines/en/integrity-authenticity"


def caption(topic, account):
    """The topic's caption and hashtags. The topic's own tags come first; the
    account's standing tags fill what is left of the hashtag limit, in the
    order account.json lists them."""
    tags = list(dict.fromkeys(topic["hashtags"]))
    if len(tags) > HASHTAG_LIMIT:
        raise ValueError(f"topic has {len(tags)} hashtags; at most {HASHTAG_LIMIT} are allowed")
    for tag in account["hashtags"]:
        if len(tags) < HASHTAG_LIMIT and tag not in tags:
            tags.append(tag)
    text = topic["caption"].strip() + "\n\n" + " ".join(tags)
    if utf16_length(text) > CAPTION_LIMIT:
        raise ValueError(f"caption is {utf16_length(text)} characters; "
                         f"at most {CAPTION_LIMIT} are allowed")
    return text


def utf16_length(text):
    """Length as Buffer counts TikTok text: in UTF-16 code units, so an emoji
    counts as two."""
    return len(text.encode("utf-16-le")) // 2


def ai_label(topic, account):
    """Whether TikTok's AI-generated label applies to this video, and why."""
    visuals = sorted({b["visual"]["type"] for b in topic["beats"] if "type" in b["visual"]})
    realistic_ai = bool(topic.get("realistic_ai_imagery", False))
    # Every video's narration is a synthetic voice, so the label goes on for
    # all of them: the profile setup's checklist asks for it, and TikTok lets
    # any post carry the label at no cost.
    return {
        "label_on": True,
        "label_on_reason": "The narration is a synthetic Kokoro voice, so the post is "
                           "marked as AI-generated content.",
        "label_required": realistic_ai,
        "decision": ("Label required: the video shows realistic AI-made scenes or people."
                     if realistic_ai else
                     "Not required: nothing in the video is a realistic-looking AI-made scene or person."),
        "rule": AI_RULE,
        "rule_source": AI_RULE_URL,
        "visuals": {
            "drawn_by_code": visuals,
            "ai_generated_pictures": [],
        },
        "voice": (f"Synthetic narration from Kokoro-82M (voice {account['voice']}), a generic "
                  "voice that imitates no real person. TikTok's rule names realistic scenes "
                  "or people, not narration, but the label is switched on for this voice "
                  "all the same (label_on)."),
        "checked": date.today().isoformat(),
    }


def private_words():
    if not PRIVATE_WORDS.exists():
        return []
    return [w.strip() for w in PRIVATE_WORDS.read_text(encoding="utf-8").splitlines()
            if w.strip() and not w.startswith("#")]


def privacy_problems(texts):
    """Every private word found in any of `texts`, case-insensitively."""
    found = []
    for word in private_words():
        pat = re.compile(r"\b" + re.escape(word) + r"\b", re.I)
        for label, text in texts.items():
            if pat.search(text):
                found.append(f"{label} contains a private word")
    return found
