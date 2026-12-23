"""The fact-check pass: every claim is quoted from its source page, and every
number a viewer hears or reads is found in a cited quote or worked out from
one.

A topic fails when
- a quote is not on its source page as fetched,
- a narrated sentence (other than the outro) cites no claim,
- a number in the narration, an on-screen label, the hook title, the
  headline, the search phrase, the cover or the post caption is neither in a
  quote nor a checked derivation.
"""
import ast
import operator
import re

from .sources import fetch, normalize

NUMBER = re.compile(r"(?<![\w.])\d+(?:,\d{3})*(?:\.\d+)?")
TEXT_KEYS = {"label", "labels", "text", "title", "value", "caption", "note",
             "left", "right", "top", "bottom", "before", "after", "unit"}


class FactCheckError(Exception):
    pass


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg}


def _eval(expr: str) -> float:
    """Arithmetic only: derivations are numbers from quotes and + - * / **."""
    def ev(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.operand))
        raise FactCheckError(f"derivation uses something other than arithmetic: {expr}")
    return ev(ast.parse(expr, mode="eval").body)


def _strings(obj, key=None):
    if isinstance(obj, str):
        if key in TEXT_KEYS:
            yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _strings(v, k)
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v, key)


def numbers_in(text: str):
    return NUMBER.findall(text)


def _in_quote(num: str, quotes) -> bool:
    pat = re.compile(r"(?<![\d.,])" + re.escape(num) + r"(?![\d]|,\d)")
    return any(pat.search(q) for q in quotes)


def check(topic: dict) -> dict:
    sources = topic["sources"]
    claims = topic["claims"]
    problems, rows = [], []

    pages = {sid: fetch(url) for sid, url in sources.items()}
    quotes = {}
    for cid, c in claims.items():
        if c["source"] not in pages:
            problems.append(f"claim {cid} names unknown source {c['source']}")
            continue
        q = normalize(c["quote"])
        found = q in pages[c["source"]]["text"]
        if not found:
            problems.append(f"claim {cid}: quote not found on {sources[c['source']]}")
        quotes[cid] = q
        rows.append({"claim": cid, "source": sources[c["source"]],
                     "retrieved": pages[c["source"]]["retrieved"],
                     "quote": c["quote"], "found": found})

    derived = {}
    for d in topic.get("derived", []):
        got = _eval(d["expr"])
        want = float(d["value"].replace(",", ""))
        tol = d.get("tolerance", 0.05)
        ok = abs(got - want) <= tol * abs(want)
        if not ok:
            problems.append(f"derived {d['value']} from {d['expr']} gives {got:.4g}")
        derived[d["value"]] = {**d, "result": got, "ok": ok}

    all_quotes = list(quotes.values())

    def number_ok(n, where):
        if _in_quote(n, all_quotes) or n in derived:
            return True
        problems.append(f"{where}: number {n} is in no cited quote or derivation")
        return False

    beats = []
    for i, beat in enumerate(topic["beats"], 1):
        cited = beat.get("claims", [])
        for cid in cited:
            if cid not in claims:
                problems.append(f"beat {i} cites unknown claim {cid}")
        if beat.get("kind") != "outro" and not cited:
            problems.append(f"beat {i} states something but cites no claim")
        texts = [beat["text"]] + list(_strings(beat.get("visual", {})))
        nums = [n for t in texts for n in numbers_in(t)]
        for n in nums:
            number_ok(n, f"beat {i}")
        beats.append({"n": i, "text": beat["text"], "claims": cited, "numbers": nums})

    for field in ("headline", "hook", "search_phrase", "cover_title", "caption"):
        for n in numbers_in(topic.get(field, "")):
            number_ok(n, field)

    report = {"topic": topic["id"], "passed": not problems, "problems": problems,
              "claims": rows, "derived": list(derived.values()), "beats": beats}
    return report


def markdown(report: dict, topic: dict) -> str:
    out = [f"# Fact-check: {topic['headline']}", "",
           f"Result: {'PASSED' if report['passed'] else 'FAILED'}", ""]
    if report["problems"]:
        out += ["## Problems", ""] + [f"- {p}" for p in report["problems"]] + [""]
    out += ["## Claims and where they were found", ""]
    for r in report["claims"]:
        mark = "found" if r["found"] else "NOT FOUND"
        out += [f"- **{r['claim']}** ({mark}, read {r['retrieved']}): \"{r['quote']}\"",
                f"  {r['source']}"]
    if report["derived"]:
        out += ["", "## Numbers worked out from the quotes", ""]
        for d in report["derived"]:
            out.append(f"- {d['value']} = {d['expr']} = {d['result']:.4g} ({d.get('note', '')})")
    out += ["", "## Narration, sentence by sentence", ""]
    for b in report["beats"]:
        cites = ", ".join(b["claims"]) or "no claim (outro)"
        out.append(f"{b['n']}. {b['text']}  \n   cites: {cites}")
    return "\n".join(out) + "\n"
