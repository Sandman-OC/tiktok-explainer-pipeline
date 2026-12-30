"""The shape rules every topic keeps, from the growth research on what wins
in both niches: open on motion under a short title, say the searched words
first, keep jokes to the end, and for the short loop format keep to 7 to 10
seconds with no voice.

    problems(topic) -> list of reasons the topic breaks a rule ([] when none)
"""
import re

HOOK_WORDS = (3, 6)          # words in the title on screen from the first frame
LOOP_SECONDS = (7.0, 10.0)   # length of a loop-format video
# Scenes that open on a still picture rather than something moving.
STILL_SCENES = {"stat"}


def is_loop(topic):
    return topic.get("format") == "loop"


def _words(text):
    return re.findall(r"[a-z0-9']+", text.lower().replace("’", "'"))


def problems(topic):
    found = []
    hook = topic.get("hook", "")
    n = len(hook.split())
    if not HOOK_WORDS[0] <= n <= HOOK_WORDS[1]:
        found.append(f"hook has {n} words; the title on screen takes "
                     f"{HOOK_WORDS[0]} to {HOOK_WORDS[1]}")

    phrase = topic.get("search_phrase", "")
    if not phrase:
        found.append("no search_phrase: the caption must open with the words people search")
    else:
        if _words(topic.get("caption", ""))[:len(_words(phrase))] != _words(phrase):
            found.append(f"caption does not start with the search phrase \"{phrase}\"")
        if not is_loop(topic):
            first = " ".join(_words(topic["beats"][0]["text"]))
            if " ".join(_words(phrase)) not in first:
                found.append(f"first spoken sentence does not say the search phrase \"{phrase}\"")

    if is_loop(topic):
        secs = topic.get("seconds", 0)
        if not LOOP_SECONDS[0] <= secs <= LOOP_SECONDS[1]:
            found.append(f"loop is {secs} s; loops last {LOOP_SECONDS[0]:g} to {LOOP_SECONDS[1]:g} s")
        if any(b.get("text") for b in topic["beats"]):
            found.append("a loop has no narration, so its beats carry no text")
    kinds = [b.get("kind") for b in topic["beats"]]
    if "joke" in kinds and any(k not in ("joke", "outro") for k in kinds[kinds.index("joke"):]):
        found.append("a fact follows a joke; jokes close the video, so nobody takes one for a fact")
    first_visual = topic["beats"][0].get("visual", {})
    if first_visual.get("type") in STILL_SCENES:
        found.append("the first scene is a still; videos open on motion")
    return found
