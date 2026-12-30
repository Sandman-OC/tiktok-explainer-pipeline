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
# TikTok Support, "About AI-generated content", read 23 Dec 2026.
AI_HELP = ("We also require creators to label all AI-generated content that contains "
           "realistic images, audio and video, as explained in our Community Guidelines.")
AI_HELP_URL = "https://www.tiktok.com/support/faq_detail?id=7636670084747893268"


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
    from . import imagery, styles
    visuals = sorted({b["visual"]["type"] for b in topic["beats"] if "type" in b["visual"]})
    realistic_ai = bool(topic.get("realistic_ai_imagery", False))
    loop = topic.get("format") == "loop"
    # Every narrated video's voice is synthetic, realistic AI audio, which
    # TikTok's help page asks to label. A loop has no voice, but its label
    # stays on too so every post on both accounts is marked the same way:
    # TikTok says the setting does not reduce a video's reach.
    reason = ("No narration; the label stays on, as on every post of this account. "
              if loop else
              "The narration is a synthetic Kokoro voice, realistic AI-generated audio. ")
    voices = [account["voices"][who] for who in topic["cast"]] if topic.get("cast") else [account["voice"]]
    art, craft = styles.has_art(topic), styles.craft(topic)
    return {
        "label_on": True,
        "label_on_reason": reason + "TikTok asks creators \"to label all AI-generated content "
                           "that contains realistic images, audio and video\".",
        "label_on_source": AI_HELP_URL,
        "label_required": realistic_ai,
        "decision": ("Label required: the video shows realistic AI-made scenes or people."
                     if realistic_ai else
                     "Not required: nothing in the video is a realistic-looking AI-made scene or person."
                     + (" Its room, characters and opening shot are AI-made, as anime drawings." if art else "")
                     + (f" Its {craft} backgrounds and props are AI-made." if craft else "")),
        "rule": AI_RULE,
        "rule_source": AI_RULE_URL,
        "help_page_rule": AI_HELP,
        "visuals": {
            "style": styles.of(topic),
            "drawn_by_code": visuals,
            "characters_drawn_by_code": [] if art else list(topic.get("cast", [])),
            "real_imagery": imagery.records(topic, account),
            "ai_generated_pictures": [f"{what}, made in ComfyUI with FLUX.2 klein 4B and Wan 2.2" for what in
                                      ("the anime room and its characters", "the moving opening shot")] if art else
                                     [f"the {craft} backgrounds and props, made in ComfyUI with FLUX.2 klein 4B"]
                                     if craft else [],
        },
        "sound": "Effects and ambient bed synthesised in code; no music or downloaded audio.",
        "voice": (None if loop else
                  f"Synthetic narration from Kokoro-82M ({'voices' if len(voices) > 1 else 'voice'} "
                  f"{' and '.join(voices)}), generic voices that imitate no real person."),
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
