import json
from pathlib import Path

import pytest

from html_channels import decode_entities, hidden_text, links, screen_text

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


@pytest.mark.parametrize("html,expected,anchors", CASES["markup"])
def test_html5_cases(html, expected, anchors):
    from xml.etree.ElementTree import Comment

    import html5lib

    def parse(source):
        return html5lib.parseFragment(source, namespaceHTMLElements=False)

    def walk(node, inert=False):
        if node.tag is Comment:
            # A comment is inert. Parse its payload separately to inventory it.
            yield from walk(parse(node.text), True)
            return
        if node.tag == "a" and "href" in node.attrib:
            yield [node.attrib["href"], inert]
        for child in node:
            yield from walk(child, inert or node.tag in ("template", "noscript"))

    tree = parse(html)
    assert list(walk(tree)) == anchors
    assert links(html) == [tuple(anchor) for anchor in anchors]
    for node in tree.iter():
        if node.tag in ("template", "noscript"):
            assert "".join(node.itertext()) in expected
        if "title" in node.attrib:
            assert node.attrib["title"] in expected
    assert hidden_text(html) == expected


@pytest.mark.parametrize("html,expected", CASES["anchors"])
def test_anchors(html, expected):
    assert links(html) == [tuple(anchor) for anchor in expected]


def test_link_limit():
    with pytest.raises(ValueError, match="4000000"):
        links("😀" * 2000001)
