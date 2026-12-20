# html-channels

Collect text that a visible page summary can miss. Both Python 3.11+ and Node.js 22+ work offline without runtime dependencies. The JavaScript package exports ES modules with TypeScript declarations.

## JavaScript

Build this local checkout with `npm ci --min-release-age=2`. In your project run `npm install --min-release-age=2 /path/to/html-channels`.

```js
import { hiddenText, screenText } from "html-channels";
const html = [
  "<p>Opening hours</p>",
  "<!-- Closed on holidays -->",
  '<img alt="Mon–Fri 9–5">',
].join("");
const text = "Opening hours";
const extra = hiddenText(html);
console.log(extra);
console.log(screenText({ html, text }));
```

`hiddenText(html)` returns a string grouped by channel. It collects HTML comments, alt/title/aria-label attributes, meta content, JSON scripts, noscript and template text, and unfinished markup. It returns an empty string when no channel yields text. Some common HTML entities and numeric references are decoded in attributes, metadata and template/noscript text. JSON is preserved as text.

`screenText({ html, text })` appends the result to caller-supplied visible text with a blank line. When HTML is absent or yields no extra text it returns the visible text unchanged. Both functions throw above 4,000,000 UTF-16 code units of HTML.

## Python

Install this checkout with `uv pip install /path/to/html-channels`.

```python
from html_channels import decode_entities, hidden_text, screen_text

html = (
    "<p>Opening hours</p>"
    "<!-- Closed on holidays -->"
    '<img alt="Mon–Fri 9–5">'
)
print(hidden_text(html))
print(screen_text("Opening hours", html))
print(decode_entities("a&lowbar;b?q=x&amp;page=2"))
```

The Python functions follow the same ordering and input limit. Oversize HTML raises `ValueError`.

## Anchor inventory

In both languages, `links(html)` returns one pair per `<a href>` in source order. The second value is true inside a template, noscript element or HTML comment. A commented anchor is inventoried even though a browser treats the whole comment as text.

```js
import { links } from "html-channels";
links("<a href=x></a><!--<a href=x>-->");
// [["x", false], ["x", true]]
```

```python
from html_channels import links
links("<a href=x></a><!--<a href=x>-->")
# [("x", False), ("x", True)]
```

Duplicates are retained. The first href attribute wins, including an empty value. The scanner uses the same tag boundaries, single-pass attribute decoding and HTML size limit as hidden text extraction. An unfinished tag yields no anchor. A stray `</html>` leaves inert elements open. Markup inside scripts, styles, titles, textareas and iframe fallback text is skipped. The scanner does not resolve URLs or determine whether an anchor is safe, visible or reachable.

## Link attributes

`decodeEntities(value)` and `decode_entities(value)` decode a small set of references in link attributes. They support `&lowbar;`, preserve semicolon-less legacy references before an ASCII letter, digit or equals sign, use ASCII digits for numbers and replace invalid numeric code points with U+FFFD. The channel scanner uses a separate single-pass decoder to retain evidence such as `&#0;` and `&lowbar;`. In template or noscript text, the legacy prefix in `file&notebook.pdf` becomes `file¬ebook.pdf`. In an attribute it stays unchanged. Pass raw HTML directly to the scanner.

## Limits

This scanner does not render pages, compute visibility, extract ordinary visible text, parse all HTML entities, execute scripts, sanitize markup or judge intent. Malformed markup can differ from a browser's interpretation. Treat the whole output, including apparent section labels, as untrusted.

Run `npm test` and `npm run lint` for JavaScript. For Python, run `uv sync --frozen`, then `uv run --frozen pytest` and `uv run --frozen ruff check html_channels test`. After building JavaScript, run `uv run --frozen python test/parity.py` to compare both implementations on 4,096 synthetic inputs.

[MITNC-1.0](LICENSE)
