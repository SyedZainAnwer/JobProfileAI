"""Text clean-up helpers: HTML to plain text, name normalisation, hashing."""

from __future__ import annotations

import hashlib
import html
import re
import unicodedata
from html.parser import HTMLParser

_BLOCK_TAGS = {
    "p",
    "div",
    "br",
    "li",
    "ul",
    "ol",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "tr",
    "table",
    "section",
    "article",
    "header",
    "footer",
    "blockquote",
    "hr",
}
_SKIP_TAGS = {"script", "style", "noscript", "head", "title", "svg"}
_ENTITY_RE = re.compile(r"&(?:[a-zA-Z]{2,8}|#\d{2,6}|#x[0-9a-fA-F]{2,6});")


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in _SKIP_TAGS:
            self._skip_depth += 1
        elif tag == "li":
            self.parts.append("\n• ")
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP_TAGS and self._skip_depth:
            self._skip_depth -= 1
        elif tag in _BLOCK_TAGS and tag != "li":  # the next <li> already starts a new line
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip_depth:
            self.parts.append(data)


def unescape_html(value: str, max_rounds: int = 3) -> str:
    """Undo (possibly repeated) HTML entity escaping, e.g. Greenhouse's '&amp;lt;p&amp;gt;'."""
    for _ in range(max_rounds):
        if not _ENTITY_RE.search(value):
            break
        value = html.unescape(value)
    return value


def html_to_text(value: str | None) -> str | None:
    """Convert untrusted HTML (raw or entity-escaped) into readable plain text."""
    if not value or not value.strip():
        return None
    markup = unescape_html(value)
    parser = _TextExtractor()
    try:
        parser.feed(markup)
        parser.close()
        text = "".join(parser.parts)
    except Exception:  # malformed markup: fall back to crude tag stripping
        text = re.sub(r"<[^>]+>", " ", markup)
    text = text.replace("\xa0", " ").replace("\r", "")
    text = re.sub(r"[ \t\f\v]+", " ", text)
    lines = [line.strip() for line in text.split("\n")]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    text = re.sub(r"(•\s*\n+)+", "• ", text)  # bullets split from their text by nested <p>
    return text or None


def fold(value: str) -> str:
    """Lowercase, strip accents (ü -> u) and collapse whitespace."""
    decomposed = unicodedata.normalize("NFKD", value.casefold().replace("ß", "ss"))
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", stripped).strip()


_GENDER_MARKERS = re.compile(
    r"[\(\[]\s*(?:[mwfdxhi]\s*[/|,]\s*){1,3}[mwfdxhi]\s*[\)\]]"  # (m/w/d), (f/m/x), (w|m|d)
    r"|[\(\[]\s*(?:all genders?|alle geschlechter|gn\*?|m/w/d|w/m/d)\s*[\)\]]",
    re.IGNORECASE,
)
_LEGAL_SUFFIXES = re.compile(
    r"\b(gmbh\s*&\s*co\.?\s*kg(?:aa)?|gmbh|mbh|ag|se|kg|kgaa|ohg|ug(?:\s*\(haftungsbeschrankt\))?|e\.?\s*v"
    r"|inc|ltd|llc|plc|corp(?:oration)?|co|company|s\.?a\.?r\.?l|b\.?v|n\.?v|limited)\.?$",
)


def normalize_title(title: str) -> str:
    value = _GENDER_MARKERS.sub(" ", title)
    value = fold(value)
    value = value.replace("full stack", "fullstack").replace("full-stack", "fullstack")
    value = value.replace("front end", "frontend").replace("front-end", "frontend")
    value = value.replace("back end", "backend").replace("back-end", "backend")
    value = re.sub(r"[^\w\s+#./]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def normalize_company(name: str) -> str:
    value = fold(name)
    value = re.sub(r"[,]", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    # Strip trailing legal forms repeatedly ("Foo Holding GmbH & Co. KG").
    for _ in range(3):
        new_value = _LEGAL_SUFFIXES.sub("", value).strip(" .,-&")
        if new_value == value or not new_value:
            break
        value = new_value
    value = re.sub(r"[^\w\s&+]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def sha256_hex(*parts: str | None) -> str:
    joined = "\x1f".join(part or "" for part in parts)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()
