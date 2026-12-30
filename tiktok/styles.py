"""The video styles a topic can be made in, named by its `style` field, and
the rules that keep each style test clean (TEST_PLAN.md, weeks 5 to 8).

    2d                the original drawn look (a topic with no style)
    3d-studio         Mechanism Explainer: Blender cutaways, metals under studio lights
    3d-lowpoly        Mechanism Explainer: the same Blender models, flat-shaded pastel
    flat-real-images  Space Explainer: drawn diagrams over real space images
    3d-planets        Space Explainer: the same scenes, planets rendered in Blender
    wildcard-anime    either account: the weekly wild card, the topic's scenes
                      on a screen between two original anime characters who
                      speak the narration
    wildcard-comfyui  either account: the same wild card, with its room,
                      characters and moving opening shot made in ComfyUI

    wildcard-forecast either account: the topic told as a weather forecast, in
                      cut-paper pictures made in ComfyUI and moved in code
    wildcard-arcade   either account: the topic played as an 8-bit arcade game,
                      drawn dot by dot in code
    wildcard-documentary  either account: the topic told as a hushed wildlife
                      film, in felt pictures made in ComfyUI and moved in code

    problems(topic, account) -> list of reasons the topic breaks a style rule
"""
from . import scenes_arcade, scenes_documentary, scenes_forecast
from .config import ANIME_ART

# The anime characters each account can cast (drawn in anime.py).
CHARACTERS = {"science": ("jupiter", "earth", "saturn", "mars", "moon", "sun"),
              "mechanism": ("small-gear", "big-gear")}
# Each account's ComfyUI room, and the characters as they stand in it, left
# then right.
ROOMS = {"science": ("library", ("earth", "jupiter")),
         "mechanism": ("workshop", ("small-gear", "big-gear"))}

STYLES = {
    "2d": {"kinds": ("science", "mechanism")},
    "3d-studio": {"kinds": ("mechanism",), "look": "studio"},
    "3d-lowpoly": {"kinds": ("mechanism",), "look": "lowpoly"},
    "flat-real-images": {"kinds": ("science",), "imagery": True},
    "3d-planets": {"kinds": ("science",), "imagery": True, "planets3d": True},
    "wildcard-anime": {"kinds": ("science", "mechanism"), "wildcard": True, "cast": True},
    "wildcard-comfyui": {"kinds": ("science", "mechanism"), "wildcard": True, "cast": True, "art": True},
    "wildcard-forecast": {"kinds": ("science", "mechanism"), "wildcard": True, "craft": "cut-paper"},
    "wildcard-arcade": {"kinds": ("science", "mechanism"), "wildcard": True, "all_drawn": True},
    "wildcard-documentary": {"kinds": ("science", "mechanism"), "wildcard": True, "all_drawn": True,
                             "craft": "felt"},
}
# Styles with scenes of their own, which paint the whole frame.
OWN_SCENES = {"wildcard-forecast": scenes_forecast, "wildcard-arcade": scenes_arcade,
              "wildcard-documentary": scenes_documentary}


def of(topic):
    return topic.get("style") or "2d"


def look(topic):
    """The Blender look a topic's 3D scenes render in."""
    return STYLES.get(of(topic), {}).get("look", "studio")


def planets3d(topic):
    return bool(STYLES.get(of(topic), {}).get("planets3d"))


def has_cast(topic):
    return bool(STYLES.get(of(topic), {}).get("cast"))


def has_art(topic):
    """Whether the topic's room, characters and opening shot come from ComfyUI."""
    return bool(STYLES.get(of(topic), {}).get("art"))


def craft(topic):
    """What the topic's ComfyUI scenes and props look made of, or None."""
    return STYLES.get(of(topic), {}).get("craft")


def shows_imagery(topic, account):
    """Whether real space pictures may appear, and so are credited on screen."""
    return bool(account.get("imagery")) and not STYLES.get(of(topic), {}).get("all_drawn")


def whole_frame(topic):
    """Whether the topic's scenes paint the whole frame, background included."""
    return of(topic) in OWN_SCENES


def _own_scenes(style, kind):
    module = OWN_SCENES[style]
    return module.SCIENCE if kind == "science" else module.MECHANISM


def openings():
    return sorted(p.parent.name for p in (ANIME_ART / "openings").glob("*/clip.mp4"))


def _visual_types(topic):
    return [b.get("visual", {}).get("type") for b in topic["beats"]
            if not b.get("visual", {}).get("continue")]


def voice_problems(cast, account):
    """Each speaking character has a voice of its own, shared with no one."""
    voices = account.get("voices", {})
    found = []
    for who in cast:
        shared = [w for w in voices if w != who and voices[w] == voices.get(who)]
        if who not in voices:
            found.append(f"\"{who}\" has no voice in account.json")
        elif shared:
            found.append(f"\"{who}\" shares a voice with \"{shared[0]}\" in account.json")
    return found


def problems(topic, account):
    style = of(topic)
    spec = STYLES.get(style)
    if spec is None:
        return [f"unknown style \"{style}\"; styles are {', '.join(STYLES)}"]
    found = []
    kind = account["kind"]
    if kind not in spec["kinds"]:
        found.append(f"style \"{style}\" is not one of {account['brand']}'s styles")
    if bool(topic.get("wildcard")) != bool(spec.get("wildcard")):
        found.append(f"\"wildcard\": true goes with a wildcard style and only with one; "
                     f"this topic is \"{style}\"")
    if spec.get("imagery") and not account.get("imagery"):
        found.append(f"style \"{style}\" shows real imagery, which {account['brand']} has switched off")

    types = _visual_types(topic)
    # A figure card looks the same in either 3D look, so it may sit between
    # the 3D scenes; any other drawn scene would mix the looks under test.
    if spec.get("look") and any(t not in ("cutaway3d", "stat") for t in types):
        found.append(f"every scene of a \"{style}\" topic is a cutaway3d scene or a stat card")
    if not spec.get("look") and not spec.get("wildcard") and "cutaway3d" in types:
        found.append(f"a \"{style}\" topic has no 3D scenes; give it a 3d style")
    for own in OWN_SCENES:
        name, scenes = own.removeprefix("wildcard-"), _own_scenes(own, kind)
        if style == own and any(t not in scenes for t in types):
            found.append(f"every scene of a \"{style}\" topic is one of {account['brand']}'s {name} scenes")
        if style != own and any(t in scenes for t in types):
            found.append(f"a \"{style}\" topic has no {name} scenes; give it the {own} style")
    if any("look" in b.get("visual", {}) for b in topic["beats"]):
        found.append("a scene sets no look of its own; the topic's style sets it")

    if spec.get("cast"):
        cast = topic.get("cast", [])
        known = CHARACTERS[kind]
        if len(cast) != 2 or len(set(cast)) != 2:
            found.append("an anime topic names two different characters in \"cast\"")
        for who in cast:
            if who not in known:
                found.append(f"\"{who}\" is not a {account['brand']} character; "
                             f"characters are {', '.join(known)}")
        for i, b in enumerate(topic["beats"]):
            if b.get("speaker") and b["speaker"] not in cast:
                found.append(f"beat {i + 1}'s speaker \"{b['speaker']}\" is not in the cast")
        found += voice_problems(cast, account)
        if spec.get("art"):
            seats = ROOMS[kind][1]
            if tuple(cast) != seats:
                found.append(f"the ComfyUI room holds {' and '.join(seats)}, in that order")
            if topic.get("opening") not in openings():
                found.append(f"\"opening\" names one of the opening shots: {', '.join(openings())}")
        if topic.get("format") == "loop":
            found.append("the anime characters speak the narration, so they need an explainer, not a loop")
    elif topic.get("cast") or any(b.get("speaker") for b in topic["beats"]):
        found.append(f"only an anime topic has a cast; this one is \"{style}\"")
    return found
