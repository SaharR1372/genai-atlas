"""
Fetch a candidate's full text so every explanation is written from a fetched source.

Order of preference: arXiv's HTML rendering (clean text, available for most recent
papers), then the PDF through pypdf, then the abstract alone. The returned `depth`
says which one was used and is written into the paper's `explained.depth`.
"""
from __future__ import annotations

import html
import io
import re
import time
from dataclasses import dataclass
from html.parser import HTMLParser

import requests

_HEADERS = {"User-Agent": "genai-atlas-pipeline/1.0 (research atlas curation)"}
_MIN_INTERVAL = 3.0
_last = 0.0

# Long papers are kept whole up to this size (roughly 100k to 130k tokens); beyond it the
# references and appendix are cut first. If the main text alone is longer, its middle is cut, so
# that the discussion, limitations and conclusion at its end stay. Every cut is stated in the text
# the models see.
MAX_CHARS = 400_000
TAIL_CHARS = 100_000
CUT_END = "\n\n[TEXT CUT HERE: the remainder of the paper was not provided.]"
CUT_MIDDLE = ("\n\n[TEXT CUT HERE: a middle part of the paper was not provided. "
              "The end of the main text follows.]\n\n")


@dataclass
class Source:
    text: str
    depth: str          # "full-text" or "abstract"
    origin: str         # URL the text came from
    truncated: bool = False


class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "nav", "header", "footer", "math", "svg", "button"}

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag == "math" and not self._skip:
            # arXiv HTML carries each formula's LaTeX in `alttext`; keep that so numbers
            # written as math (sigma = 0.5, 4x compression) survive extraction.
            alt = dict(attrs).get("alttext")
            if alt:
                self.parts.append(f" ${alt}$ ")
        if tag in self.SKIP:
            self._skip += 1
        elif tag in ("p", "div", "section", "h1", "h2", "h3", "h4", "li", "tr", "br", "figcaption"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def _get(url: str, timeout: int = 60) -> requests.Response | None:
    global _last
    wait = _MIN_INTERVAL - (time.monotonic() - _last)
    if wait > 0:
        time.sleep(wait)
    _last = time.monotonic()
    try:
        return requests.get(url, headers=_HEADERS, timeout=timeout)
    except requests.RequestException:
        return None


def _html_text(arxiv: str) -> str | None:
    resp = _get(f"https://arxiv.org/html/{arxiv}")
    if resp is None or resp.status_code != 200 or "ltx_document" not in resp.text:
        return None
    p = _TextExtractor()
    p.feed(resp.text)
    text = html.unescape("".join(p.parts))
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    return text if len(text) > 5000 else None


def _pdf_text(arxiv: str) -> str | None:
    try:
        from pypdf import PdfReader
    except ImportError:
        return None
    resp = _get(f"https://arxiv.org/pdf/{arxiv}", timeout=120)
    if resp is None or resp.status_code != 200 or not resp.content.startswith(b"%PDF"):
        return None
    try:
        reader = PdfReader(io.BytesIO(resp.content))
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception:  # noqa: BLE001 - malformed PDFs are common; fall back to abstract
        return None
    text = re.sub(r"[ \t]+", " ", text).strip()
    return text if len(text) > 5000 else None


def shorten(text: str) -> tuple[str, bool]:
    """The text within MAX_CHARS, and whether anything was cut."""
    if len(text) <= MAX_CHARS:
        return text, False
    heads = [m.start() for m in re.finditer(r"^[ \t]*(?:\d+\.?[ \t]+)?(?:References|REFERENCES|Bibliography)[ \t]*$",
                                            text, re.M)]
    # The first heading in the body; one in a contents list at the very start does not count.
    end = next((h for h in heads if h > len(text) // 20), None)
    if end is None or end <= MAX_CHARS:
        return text[:MAX_CHARS] + CUT_END, True
    return text[:MAX_CHARS - TAIL_CHARS] + CUT_MIDDLE + text[end - TAIL_CHARS:end] + CUT_END, True


def fetch(arxiv: str, abstract: str) -> Source:
    for getter, label in ((_html_text, "html"), (_pdf_text, "pdf")):
        text = getter(arxiv)
        if text:
            text, truncated = shorten(text)
            url = f"https://arxiv.org/{label}/{arxiv}"
            return Source(text=text, depth="full-text", origin=url, truncated=truncated)
    return Source(text=abstract, depth="abstract", origin=f"https://arxiv.org/abs/{arxiv}")
