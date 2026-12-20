"""Compare the built JS package against Python offline with one Node invocation."""

import itertools
import json
import subprocess

from html_channels import decode_entities, hidden_text, links, screen_text

parts = [
    '<a href="İ日本語&amp;x">',
    "<!-- note -->",
    "<template>",
    "</template>",
    '<img alt="a>b">',
    "<img alt=",
    "<a href=file&notebook.pdf>",
    "<!--<a href=hidden>-->",
    '<script type="application/json">',
    "</SCRIPT >",
    "<noscript>x</noscript>",
    "&#32;a",
    '<a href="',
    '<a data-x=1">',
    "<!--",
    "<style>",
]
inputs = ["".join(group) for group in itertools.product(parts, repeat=3)]
script = """
import {readFileSync} from 'node:fs';
import {hiddenText, screenText, decodeEntities, links} from 'html-channels';
const inputs = JSON.parse(readFileSync(0,'utf8'));
console.log(JSON.stringify(inputs.map(html=>[hiddenText(html),screenText({text:'a',html}),decodeEntities(html),links(html)])));
"""
output = subprocess.run(
    ["node", "--input-type=module", "-e", script],
    input=json.dumps(inputs),
    capture_output=True,
    check=True,
    encoding="utf8",
)
for html, expected in zip(inputs, json.loads(output.stdout), strict=True):
    actual = [
        hidden_text(html),
        screen_text("a", html),
        decode_entities(html),
        [list(pair) for pair in links(html)],
    ]
    if actual != expected:
        raise AssertionError((html, actual, expected))
print(len(inputs), "matching inputs for all four functions")
