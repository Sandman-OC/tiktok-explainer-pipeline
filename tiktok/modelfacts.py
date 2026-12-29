"""Each household model's fact record (tiktok/blender/facts/<model>.json):
the source quotes that back how its mechanism works, and which quotes back
each labelled part. The records use a topic's "sources" and "claims"
shape, so a topic built on a model can copy the claims it narrates.

    python -m tiktok.modelfacts [model ...]

checks every quote against its source page as fetched (and cached), the
same way the topic fact-check does, and exits 1 if any record fails.
"""
import json
import sys

from . import factcheck
from .cutaway3d import SCRIPTS

FACTS = SCRIPTS / "facts"


def models():
    """The model scripts built on the shared kit, by name."""
    return sorted(p.stem for p in SCRIPTS.glob("*.py")
                  if p.stem != "kit" and b"\nimport kit" in p.read_bytes())


def record(model):
    return json.loads((FACTS / f"{model}.json").read_text(encoding="utf-8"))


def gaps(rec):
    """What a record leaves unbacked, without fetching anything."""
    problems = []
    for cid, c in rec["claims"].items():
        if c["source"] not in rec["sources"]:
            problems.append(f"claim {cid} names unknown source {c['source']}")
    for part, cited in rec["parts"].items():
        if not cited:
            problems.append(f"part {part} cites no claim")
        for cid in cited:
            if cid not in rec["claims"]:
                problems.append(f"part {part} cites unknown claim {cid}")
    return problems


def check(model):
    rec = record(model)
    report = factcheck.check({"id": model, "headline": "", "sources": rec["sources"],
                              "claims": rec["claims"], "beats": []})
    return gaps(rec) + report["problems"]


def main(names):
    failed = False
    for model in names or models():
        problems = check(model)
        failed |= bool(problems)
        print(f"{model}: {'passed' if not problems else 'FAILED'}")
        for p in problems:
            print(f"  - {p}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
