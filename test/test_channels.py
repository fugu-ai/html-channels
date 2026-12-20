import json
from pathlib import Path

import pytest

from html_channels import decode_entities, hidden_text, screen_text

CASES = json.loads(
    Path(__file__).with_name("conformance.json").read_text(encoding="utf8")
)


@pytest.mark.parametrize("html,expected", CASES["channels"])
def test_hidden(html, expected):
    assert hidden_text(html) == expected
    assert screen_text("visible", html) == (
        "visible\n\n" + expected if expected else "visible"
    )


@pytest.mark.parametrize("text,expected", CASES["links"])
def test_decode(text, expected):
    assert decode_entities(text) == expected


def test_long_reference():
    assert decode_entities("&#" + "0" * 5000 + "65;") == "A"
    assert decode_entities("&#" + "9" * 5000 + ";") == "�"


def test_utf16_limit():
    assert hidden_text("😀" * 2_000_000) == ""
    with pytest.raises(ValueError, match="4000000"):
        hidden_text("😀" * 2_000_000 + "a")
