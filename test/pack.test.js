import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import {
	cpSync,
	mkdtempSync,
	readFileSync,
	rmSync,
	writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";

test("npm still ships both entry points after a Python wheel build", (t) => {
	const cwd = mkdtempSync(join(tmpdir(), "html-channels-"));
	t.after(() => rmSync(cwd, { recursive: true, force: true }));
	// This fixture packs prebuilt files. Some npm versions still invoke
	// prepare during a dry run even with --ignore-scripts.
	const manifest = JSON.parse(readFileSync("package.json", "utf8"));
	delete manifest.scripts;
	writeFileSync(join(cwd, "package.json"), JSON.stringify(manifest));
	cpSync("dist", join(cwd, "dist"), { recursive: true });
	// uv creates this nested ignore file in the shared build directory.
	writeFileSync(join(cwd, "dist", ".gitignore"), "*");
	writeFileSync(join(cwd, "dist", "example.whl"), "");
	const [pack] = JSON.parse(
		execFileSync(
			"npm",
			["pack", "--dry-run", "--json", "--ignore-scripts", "--offline"],
			{ cwd, encoding: "utf8" },
		),
	);
	const entries = pack.files
		.map((file) => file.path)
		.filter((name) => name.startsWith("dist/"))
		.sort();
	assert.deepEqual(entries, ["dist/index.d.ts", "dist/index.js"]);
});
