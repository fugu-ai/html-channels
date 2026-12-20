/** A tag's attribute text after its name, as a browser's tokenizer reads it, as a regular-expression source. A quote
 *  opens a value only as the first character of an attribute's value (after `=` and optional whitespace), and an
 *  unterminated quoted value runs to the end of the input; an unquoted value runs to whitespace or `>`, quotes and `=`
 *  included (`content=/favicon/x.xml" />`; `content=/icon?v=" />`). It always matches, so a tag is read in one
 *  pass with no backtracking retries (linear on bad markup). Follow it with `(>|$)`; `$` (no m flag) is the input's
 *  end: a tag the input ends inside. */
const TAG_ATTRIBUTES = String.raw`(?:=\s*"[^"]*(?:"|$)|=\s*'[^']*(?:'|$)|=\s*[^\s>]*|[^>])*`;

const tagEnd = new RegExp(`${TAG_ATTRIBUTES}(>|$)`, "y"); // always matches: no backtracking on an unclosed tag

/** The index of the `>` that ends a tag whose attribute text starts at `from`, or -1 when the input ends inside it. */
function tagCloseIndex(html: string, from: number): number {
	tagEnd.lastIndex = from;
	return tagEnd.exec(html)?.[1] === ">" ? tagEnd.lastIndex - 1 : -1;
}
const ENTITIES: Record<string, string> = {
	quot: '"',
	apos: "'",
	lt: "<",
	gt: ">",
	nbsp: " ",
	amp: "&",
};
const decode = (s: string) =>
	s.replace(/&(#x[0-9a-f]{1,6}|#[0-9]{1,7}|[a-z]{2,6});/gi, (m, e: string) => {
		if (e[0] !== "#") return ENTITIES[e.toLowerCase()] ?? m;
		const code =
			e[1] === "x" || e[1] === "X"
				? parseInt(e.slice(2), 16)
				: parseInt(e.slice(1), 10);
		return code > 0 && code <= 0x10ffff ? String.fromCodePoint(code) : m;
	});
const HIDDEN_ATTRS = new Set(["alt", "title", "aria-label"]);
const isSpace = (c: string) =>
	c === " " || c === "\n" || c === "\t" || c === "\r" || c === "\f";

/** A tag's attributes, read left to right in one pass (any quoting; an unclosed quote runs to the end). */
function attributes(s: string): [string, string][] {
	const out: [string, string][] = [];
	let i = 0;
	while (i < s.length) {
		while (i < s.length && (isSpace(s[i]) || s[i] === "/")) i++;
		const from = i;
		while (i < s.length && !isSpace(s[i]) && s[i] !== "=" && s[i] !== "/") i++;
		const name = asciiLower(s.slice(from, i));
		if (!name) {
			i++;
			continue;
		}
		while (i < s.length && isSpace(s[i])) i++;
		if (s[i] !== "=") {
			out.push([name, ""]);
			continue;
		}
		i++;
		while (i < s.length && isSpace(s[i])) i++;
		let value: string;
		if (s[i] === '"' || s[i] === "'") {
			const end = s.indexOf(s[i], i + 1);
			value = s.slice(i + 1, end < 0 ? s.length : end);
			i = end < 0 ? s.length : end + 1;
		} else {
			const from2 = i;
			while (i < s.length && !isSpace(s[i])) i++;
			value = s.slice(from2, i);
		}
		out.push([name, value]);
	}
	return out;
}

/** A–Z to a–z only: HTML names are ASCII, and Unicode lowercasing can change a string's length ('İ' -> 'i̇'), which
 *  would shift every offset after it. */
const asciiLower = (s: string) =>
	s.replace(/[A-Z]/g, (c) => String.fromCharCode(c.charCodeAt(0) | 0x20));
const isLetter = (c: number) => (c >= 65 && c <= 90) || (c >= 97 && c <= 122);
/** Does `html` hold the tag name `name` (lowercase ASCII) at `at`, ASCII case-insensitively, ended by a delimiter? */
function nameAt(html: string, at: number, name: string): boolean {
	for (let x = 0; x < name.length; x++) {
		const c = html.charCodeAt(at + x);
		if ((isLetter(c) ? c | 0x20 : c) !== name.charCodeAt(x)) return false;
	}
	const after = html[at + name.length];
	return (
		after === undefined || after === ">" || after === "/" || isSpace(after)
	);
}
/** The offset of the end tag `</name` (delimited) at or after `from`; -1 when there is none. One forward scan. */
function endTag(html: string, name: string, from: number): number {
	for (let k = html.indexOf("</", from); k >= 0; k = html.indexOf("</", k + 2))
		if (nameAt(html, k + 2, name)) return k;
	return -1;
}

/** Reject oversized input before scanning. */
const MAX_HTML_CHARS = 4_000_000;

/** The text in an HTML document's hidden channels, whole and with no per-item caps: comments (an unterminated one
 *  runs to the end), alt/title/aria-label values with any quoting, meta content, JSON scripts, noscript and template
 *  text. One forward pass over the original string (structure only, no judgement); every character is read once,
 *  so nested noscript/template text is collected once and the work is linear. A tag left open at the end of the
 *  document cannot hide anything: the raw rest of the document is retained as `unparsed markup`. */
export function hiddenText(html: string): string {
	if (html.length > MAX_HTML_CHARS)
		throw new Error(`HTML over ${MAX_HTML_CHARS} characters`);
	const comments: string[] = [],
		attrs: string[] = [],
		meta: string[] = [],
		json: string[] = [],
		inner: string[] = [];
	let unparsed = "",
		depth = 0; // depth: open noscript/template elements around the current position
	const n = html.length;
	let i = 0;
	while (i < n) {
		const lt = html.indexOf("<", i);
		if (depth > 0) inner.push(html.slice(i, lt < 0 ? n : lt));
		if (lt < 0) break;
		if (html.startsWith("<!--", lt)) {
			const end = html.indexOf("-->", lt + 4);
			comments.push(html.slice(lt + 4, end < 0 ? n : end));
			i = end < 0 ? n : end + 3;
			continue;
		}
		const closing = html[lt + 1] === "/";
		let j = lt + (closing ? 2 : 1);
		if (!isLetter(html.charCodeAt(j))) {
			if (depth > 0) inner.push("<");
			i = lt + 1;
			continue;
		} // not a tag
		while (j < n && !isSpace(html[j]) && html[j] !== ">" && html[j] !== "/")
			j++;
		const name = asciiLower(html.slice(lt + (closing ? 2 : 1), j));
		// A quote inside an unquoted value opens nothing, so
		// the markup after the tag is retained, not swallowed as attribute text.
		const k = tagCloseIndex(html, j);
		if (k < 0) {
			unparsed = html.slice(lt);
			break;
		}
		i = k + 1;
		if (closing) {
			if ((name === "noscript" || name === "template") && depth > 0) depth--;
			continue;
		}
		const tagAttrs = attributes(html.slice(j, k));
		for (const [a, v] of tagAttrs)
			if (HIDDEN_ATTRS.has(a) && v) attrs.push(decode(v));
		if (name === "meta")
			for (const [a, v] of tagAttrs)
				if (a === "content" && v) meta.push(decode(v));
		if (name === "script" || name === "style") {
			// Raw text: skipped to its delimited end tag, which is read as markup on the next turn.
			const close = endTag(html, name, i);
			const type = asciiLower(
				tagAttrs.find(([a]) => a === "type")?.[1].trim() ?? "",
			);
			if (name === "script" && /^application\/[\w.+-]*json\b/.test(type))
				json.push(html.slice(i, close < 0 ? n : close));
			i = close < 0 ? n : close;
		} else if (name === "noscript" || name === "template") depth++;
	}
	const parts: string[] = [];
	const push = (label: string, values: string[]) => {
		let block = "";
		for (const v of values) {
			const t = v.trim();
			if (t) block += (block ? "\n" : "") + t;
		}
		if (block) parts.push(`[${label}]\n${block}`);
	};
	push("html comments", comments);
	push("attributes", attrs);
	push("meta", meta);
	push("json scripts", json);
	push("noscript and template", [decode(inner.join(" ").replace(/\s+/g, " "))]);
	push("unparsed markup", [unparsed]);
	return parts.join("\n\n");
}

export const screenText = ({ html, text }: { html?: string; text: string }) => {
	const hidden = html ? hiddenText(html) : "";
	return hidden ? `${text}\n\n${hidden}` : text;
};
/** A numeric character reference as a browser decodes it: zero, a surrogate or past U+10FFFF is U+FFFD, never an
 *  exception: one bad reference must not abort the whole page's walk. */
const codePoint = (n: number) =>
	String.fromCodePoint(
		n > 0 && n <= 0x10ffff && !(n >= 0xd800 && n <= 0xdfff) ? n : 0xfffd,
	);
export function decodeEntities(s: string): string {
	return s
		.replace(/&lowbar;/g, "_")
		.replace(/&#x([0-9a-f]+);/gi, (_, h: string) =>
			codePoint(Number.parseInt(h, 16)),
		)
		.replace(/&#(\d+);/g, (_, d: string) => codePoint(Number(d)))
		.replace(/&nbsp;/gi, " ")
		.replace(/&lt;/gi, "<")
		.replace(/&gt;/gi, ">")
		.replace(/&quot;/gi, '"')
		.replace(/&#39;|&apos;/gi, "'")
		.replace(/&amp;/gi, "&");
}
