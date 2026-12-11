"""
Fetch a candidate's full text so every explanation is written from a fetched source (D004).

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

# Long papers are kept whole up to this size (roughly 75k tokens); beyond it the
# appendix is cut, and the cut is stated in the text both models see.
MAX_CHARS = 300_000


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


def fetch(arxiv: str, abstract: str) -> Source:
    for getter, label in ((_html_text, "html"), (_pdf_text, "pdf")):
        text = getter(arxiv)
        if text:
            truncated = len(text) > MAX_CHARS
            if truncated:
                text = text[:MAX_CHARS] + "\n\n[TEXT CUT HERE: the remainder of the paper was not provided.]"
            url = f"https://arxiv.org/{label}/{arxiv}"
            return Source(text=text, depth="full-text", origin=url, truncated=truncated)
    return Source(text=abstract, depth="abstract", origin=f"https://arxiv.org/abs/{arxiv}")
