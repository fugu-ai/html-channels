"""Extract text from selected HTML channels without rendering the document."""

import re
import string
from html.entities import html5

__all__ = ["decode_entities", "hidden_text", "links", "screen_text"]

_SPACE = " \t\r\n\f"
# ECMAScript whitespace for trim(), tag boundaries and text normalization.
_WS = (
    _SPACE
    + "\v\xa0\u1680\u2028\u2029\u202f\u205f\u3000\ufeff"
    + "".join(map(chr, range(0x2000, 0x200B)))
)
_RUN = re.compile(f"[{_WS}]+")
_LOWER = str.maketrans(string.ascii_uppercase, string.ascii_lowercase)
_LEGACY = {key: value for key, value in html5.items() if not key.endswith(";")}
_PREFIX = "|".join(sorted(_LEGACY, key=len, reverse=True))
_BARE = re.compile(rf"&({_PREFIX})(?![a-zA-Z0-9=;])")
_ENTITY = re.compile(
    r"&(?:([a-zA-Z][a-zA-Z0-9]{0,30}|#[xX][0-9a-fA-F]{1,6}|#[0-9]{1,7});|("
    + _PREFIX
    + r"))"
)
_NAMES = {"quot": '"', "apos": "'", "lt": "<", "gt": ">", "nbsp": " ", "amp": "&"}


def _reference(m: re.Match[str], attribute=True) -> str:
    if m[2]:
        if (
            attribute
            and m.end() < len(m.string)
            and m.string[m.end()] in string.ascii_letters + string.digits + "="
        ):
            return m[0]
        return _LEGACY[m[2]]
    name = m[1].lower()
    if not name.startswith("#"):
        return _NAMES.get(name, _LEGACY.get(m[1], m[0]))
    n = int(name.removeprefix("#x"), 16) if name.startswith("#x") else int(name[1:])
    return chr(n) if 0 < n <= 0x10FFFF else m[0]


def _point(digits: str, base: int) -> str:
    # Avoid unbounded integer conversion even with thousands of leading zeros.
    digits = digits.lstrip("0") or "0"
    n = int(digits, base) if len(digits) <= 7 else 0
    return chr(n) if 0 < n <= 0x10FFFF and not 0xD800 <= n <= 0xDFFF else "\ufffd"


def decode_entities(text: str) -> str:
    """Decode link attributes, including lowbar and invalid numeric references."""
    text = _BARE.sub(lambda m: _LEGACY[m[1]], text)
    text = text.replace("&lowbar;", "_")
    text = re.sub(r"&#[xX]([0-9a-fA-F]+);", lambda m: _point(m[1], 16), text)
    text = re.sub(r"&#([0-9]+);", lambda m: _point(m[1], 10), text)
    for name, value in (
        ("nbsp", " "),
        ("lt", "<"),
        ("gt", ">"),
        ("quot", '"'),
        ("apos", "'"),
        ("amp", "&"),
    ):
        pattern = r"&#39;|&apos;" if name == "apos" else f"&{name};"
        text = re.sub(pattern, value, text, flags=re.IGNORECASE | re.ASCII)
    return text


def _tag_end(html: str, i: int) -> int:
    # Only a quote immediately following '=' and whitespace opens a quoted value.
    while i < len(html):
        if html[i] == ">":
            return i
        if html[i] != "=":
            i += 1
            continue
        i += 1
        while i < len(html) and html[i] in _WS:
            i += 1
        if i < len(html) and html[i] in "\"'":
            i = html.find(html[i], i + 1)
            if i < 0:
                return -1
            i += 1
        else:
            while i < len(html) and html[i] not in _WS + ">":
                i += 1
    return -1


_ATTR = re.compile(
    r"""([^ \t\r\n\f=/]+)(?:[ \t\r\n\f]*=[ \t\r\n\f]*(?:"([^"]*)"|'([^']*)'|([^ \t\r\n\f]*)))?"""
)
_TAG = re.compile(r"<(/?)([A-Za-z][^ \t\r\n\f>/]*)")
_END = {
    name: re.compile(rf"</{name}(?=[ \t\r\n\f>/]|\Z)", re.ASCII | re.IGNORECASE)
    for name in (
        "script",
        "style",
        "textarea",
        "title",
        "iframe",
        "xmp",
        "noembed",
        "noframes",
    )
}


def hidden_text(html: str) -> str:
    """Group text by channel. Reject HTML longer than four million UTF-16 units."""
    return _scan(html)


def links(html: str) -> list[tuple[str, bool]]:
    """Anchor hrefs in source order, including duplicates and commented anchors."""
    anchors: list[tuple[str, bool]] = []
    _scan(html, anchors)
    return anchors


def _scan(
    html: str, anchors: list[tuple[str, bool]] | None = None, in_comment: bool = False
) -> str:
    if len(html) > 4_000_000 or (
        len(html) > 2_000_000
        and len(html.encode("utf-16-le", "surrogatepass")) > 8_000_000
    ):
        raise ValueError("HTML over 4000000 characters")
    comments, attrs, meta, scripts, inner = [], [], [], [], []
    unparsed = ""
    i = 0
    inert: list[str] = []
    while i < len(html):
        lt = html.find("<", i)
        if anchors is None and inert:
            inner.append(html[i : lt if lt >= 0 else len(html)])
        if lt < 0:
            break
        if html.startswith("<!--", lt):
            end = html.find("-->", lt + 4)
            payload = html[lt + 4 : end if end >= 0 else len(html)]
            if anchors is None:
                comments.append(payload)
            elif not in_comment:
                _scan(payload, anchors, True)
            i = end + 3 if end >= 0 else len(html)
            continue
        tag = _TAG.match(html, lt)
        if not tag:
            if anchors is None and inert:
                inner.append("<")
            i = lt + 1
            continue
        name = tag[2].translate(_LOWER)
        end = _tag_end(html, tag.end())
        if end < 0:
            unparsed = html[lt:]
            break
        i = end + 1
        if tag[1]:
            if inert and inert[-1] == name:
                inert.pop()
            continue
        kind = None
        for match in _ATTR.finditer(html, tag.end(), end):
            if anchors is not None and name != "a":
                break
            key = match[1].translate(_LOWER)
            value = match[2] or match[3] or match[4] or ""
            if anchors is not None:
                if key == "href":
                    anchors.append(
                        (_ENTITY.sub(_reference, value), in_comment or bool(inert))
                    )
                    break
                continue
            if key in ("title", "alt", "aria-label") and value:
                attrs.append(_ENTITY.sub(_reference, value))
            if name == "meta" and key == "content" and value:
                meta.append(_ENTITY.sub(_reference, value))
            if key == "type" and kind is None:
                kind = value.strip(_WS).translate(_LOWER)
        if name in _END:
            close = _END[name].search(html, i)
            stop = close.start() if close else len(html)
            if name == "script" and re.match(
                r"application/[\w.+-]*json\b", kind or "", re.ASCII
            ):
                scripts.append(html[i:stop])
            if anchors is None and inert and name not in ("script", "style"):
                inner.append(html[i:stop])
            i = stop
        elif name in ("template", "noscript"):
            inert.append(name)

    if anchors is not None:
        return ""
    parts = []
    for label, values in [
        ("html comments", comments),
        ("attributes", attrs),
        ("meta", meta),
        ("json scripts", scripts),
        (
            "noscript and template",
            [
                _ENTITY.sub(
                    lambda m: _reference(m, False), _RUN.sub(" ", " ".join(inner))
                )
            ],
        ),
        ("unparsed markup", [unparsed]),
    ]:
        block = "\n".join(t for v in values if (t := v.strip(_WS)))
        if block:
            parts.append(f"[{label}]\n{block}")
    return "\n\n".join(parts)


def screen_text(text: str, html: str | None = None) -> str:
    """Append hidden channels to supplied visible text."""
    extra = hidden_text(html) if html else ""
    return f"{text}\n\n{extra}" if extra else text
