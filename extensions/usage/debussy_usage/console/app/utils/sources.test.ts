import { test } from "node:test";
import assert from "node:assert/strict";
import { globSync, readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const LAYER = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");

// Everything the layer sends goes through the console's own gateway composable, to the console's origin (ADR 0085, D1: nothing leaves the machine).
test("the layer reaches the network only through useGateway, and names no other origin", () => {
  const files = globSync("**/*.{ts,vue}", { cwd: LAYER }).filter((f) => !f.endsWith(".test.ts"));
  assert.ok(files.length >= 3, "the layer's files are not found: the guard would hold nothing");
  for (const file of files) {
    const text = readFileSync(resolve(LAYER, file), "utf8");
    for (const bad of [/\bfetch\(/, /\$fetch/, /sendBeacon/, /https?:\/\//, /(?<![:\w])\/\/[a-z0-9.-]+\.[a-z]{2,}\b/i, /XMLHttpRequest/, /WebSocket/]) {
      assert.doesNotMatch(text, bad, `${file} reaches out: ${bad}`);
    }
  }
});
