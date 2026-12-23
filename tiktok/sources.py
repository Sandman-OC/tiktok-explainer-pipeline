"""Fetch each source page once and keep its readable text for the fact-check."""
import hashlib
import json
import re
from datetime import date
from html.parser import HTMLParser

from .config import CACHE
from .net import get

# An honest tool name: Wikipedia rate-limits requests that claim to be a browser.
UA = "tiktok-explainer-pipeline/1.0 (local fact-checker)"


class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "template"}
    BLOCK = {"p", "li", "h1", "h2", "h3", "h4", "div", "br", "tr", "td", "section"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        if tag in self.BLOCK:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def _decode(raw: bytes, content_type: str) -> str:
    m = re.search(r"charset=([\w-]+)", content_type or "")
    for enc in ([m.group(1)] if m else []) + ["utf-8", "cp1252"]:
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "replace")


def normalize(text: str) -> str:
    """Fold typography so a quote matches however the page set its quotes,
    dashes, primes and spaces."""
    table = {"‘": "'", "’": "'", "“": '"', "”": '"',
             "–": "-", "—": "-", "′": "'", "″": '"',
             " ": " ", " ": " ", " ": " "}
    for k, v in table.items():
        text = text.replace(k, v)
    return re.sub(r"\s+", " ", text).strip()


def _path(url: str):
    key = hashlib.sha256(url.encode()).hexdigest()[:16]
    return CACHE / "sources" / f"{key}.json"


def fetch(url: str, refresh: bool = False) -> dict:
    """Return {url, retrieved, text}; the text is normalized page text."""
    path = _path(url)
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding="utf-8"))
    raw, ctype = get(url, UA)
    html = _decode(raw, ctype)
    parser = _Text()
    parser.feed(html)
    record = {"url": url, "retrieved": date.today().isoformat(),
              "text": normalize("".join(parser.parts))}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
    return record


def import_saved(url: str, html_file: str) -> dict:
    """Cache a page from a copy saved in a browser or by curl, for sites that
    refuse repeated automated reads. The record says it came from a saved
    copy and when that copy was made."""
    import os
    from datetime import datetime
    raw = open(html_file, "rb").read()
    parser = _Text()
    parser.feed(_decode(raw, ""))
    record = {"url": url, "via": "saved copy",
              "retrieved": datetime.fromtimestamp(os.path.getmtime(html_file)).date().isoformat(),
              "text": normalize("".join(parser.parts))}
    path = _path(url)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
    return record


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3:
        raise SystemExit("usage: python -m tiktok.sources URL SAVED_HTML_FILE")
    rec = import_saved(sys.argv[1], sys.argv[2])
    print(f"cached {rec['url']} from a saved copy made {rec['retrieved']}")
