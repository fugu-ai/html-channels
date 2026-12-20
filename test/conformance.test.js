import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { decodeEntities, hiddenText, screenText, links } from "html-channels";

const cases = JSON.parse(
	readFileSync(new URL("conformance.json", import.meta.url), "utf8"),
);
test("shared HTML conformance cases", () => {
	for (const [html, expected] of cases.channels) {
		assert.equal(hiddenText(html), expected);
		assert.equal(
			screenText({ html, text: "visible" }),
			expected ? `visible\n\n${expected}` : "visible",
		);
	}
});
test("shared link decoding cases", () => {
	for (const [input, expected] of cases.links)
		assert.equal(decodeEntities(input), expected);
});
test("shared HTML5 markup and text contexts", () => {
	for (const [html, expected] of cases.markup)
		assert.equal(hiddenText(html), expected);
});

test("inventory keeps source order, duplicate hrefs and inert comments", () => {
	for (const [html, , expected] of cases.markup)
		assert.deepEqual(links(html), expected);
	for (const [html, expected] of cases.anchors)
		assert.deepEqual(links(html), expected);
	assert.throws(() => links("😀".repeat(2000001)), /4000000/);
});
