// The curtain's drawing is code: the file the console reads is the generator's output, its layers sit on whole pixels, its vocabulary
// (the seam with curtain.css) holds, and it stays light.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { test } from "node:test";
import { OUT } from "./build.mjs";
import { curtainScene } from "./scene.mjs";

const scene = curtainScene();
const layers = [...scene.matchAll(/<svg class="curtain__layer([^"]*)" viewBox="([^"]*)" style="([^"]*)"/g)]
  .map(([, cls, viewBox, style]) => ({ mods: cls.split(" ").filter(Boolean), viewBox, style }));
const props = (style) => Object.fromEntries(style.split(";").map((p) => p.split(":")));
const count = (mod) => layers.filter((l) => l.mods.includes(`curtain__layer--${mod}`));

test("the delivered file is the generator's output", () => {
  assert.equal(readFileSync(OUT, "utf8"), scene, "clair-de-lune.svg.txt is stale: run `node scripts/curtain/build.mjs`");
});

test("every layer sits on whole pixels of the world", () => {
  assert.equal(layers.length, 19);
  for (const { viewBox, style } of layers) {
    for (const n of viewBox.split(" ")) assert.match(n, /^\d+$/, viewBox);
    for (const k of ["--sk-x", "--sk-y", "--sk-w", "--sk-h"]) assert.match(props(style)[k], /^\d+$/, style);
  }
});

test("the seam with the stylesheet: the layers, their modifiers and their properties", () => {
  for (const mod of ["rise", "drift", "shoot", "bob"]) assert.equal(count(mod).length, 1, mod);
  assert.equal(count("twinkle").length, 6);
  for (const l of count("twinkle")) assert.ok(props(l.style)["--sk-period"], l.style);
  assert.equal(count("frame").length, 6);
  for (const l of count("frame")) assert.ok(props(l.style)["--sk-period"] && props(l.style)["--sk-at"], l.style);
  assert.equal(count("rest").length, 1);
  assert.ok(count("rest")[0].mods.includes("curtain__layer--frame"));
  // the reflection: its four images fade in together; a still layer has no modifier
  assert.equal(count("fade").length, 4);
  for (const l of count("fade")) assert.ok(l.mods.includes("curtain__layer--frame"));
  assert.equal(layers.filter((l) => l.mods.length === 0).length, 3);
  for (const old of ["moon", "clouds", "boat", "back", "mid", "front"]) assert.equal(count(old).length, 0, old);
  assert.doesNotMatch(scene, /curtain__reflection|<div/);
});

test("every line is one of the forms of ADR 0114", () => {
  const ROLE = "(?:night|haze|ink|shine|moon|accent|star|sea)", D = "[Mmhvz0-9 .-]+";
  const path = `<path class="curtain__${ROLE}" d="${D}"/>|<path style="fill:url\\(#curtain-d${ROLE}-(?:[1-9]|1[0-5])\\)" d="${D}"/>`;
  const MOD = "(?: curtain__layer--(?:rise|fade|frame|rest|twinkle|drift|shoot|bob))*";
  const line = new RegExp(`^<svg class="curtain__layer${MOD}" viewBox="\\d+ \\d+ \\d+ \\d+" style="--sk-x:\\d+;--sk-y:\\d+;--sk-w:\\d+;--sk-h:\\d+(?:;--sk-period:[\\d.]+s)?(?:;--sk-at:[\\d.]+s)?" aria-hidden="true">(?:${path})*</svg>$`);
  const lines = scene.split("\n").filter(Boolean);
  assert.equal(lines.length, 19);
  for (const l of lines) assert.match(l, line, l.slice(0, 120));
});

test("the scene brings no defs: the shell draws the patterns and the word", () => {
  assert.doesNotMatch(scene, /<defs|<pattern|<symbol/);
  assert.ok(scene.match(/url\(#curtain-d/g).length > 5);
});

test("the drawing carries no style and no animation, and one svg to a line", () => {
  assert.doesNotMatch(scene, /<style|@keyframes|\sanimation|class="k\d/);
  for (const line of scene.trim().split("\n")) assert.match(line, /^<svg .*<\/svg>$/);
});

test("the drawing stays within its weight", () => {
  const bytes = Buffer.byteLength(scene), zipped = gzipSync(scene).length;
  assert.ok(bytes <= 150_000, `${bytes} bytes`);
  assert.ok(zipped <= 38_000, `${zipped} bytes gzipped`);
});

// The drawing is pinned: renaming the vocabulary (card 317, T1) must not move a pixel. The paths (`d`, `class`, `style`) do not depend on
// the names of the modifiers, so their hash, taken before the renaming, still holds after it.
const PATHS_SHA256 = "f11f5afdb71982f393fd39bc041dc1105b21e4ca326ed6e6a047094a9c53b29f";

test("the drawing is pinned: the paths, in order, are those of the lake before the renaming", () => {
  const paths = scene.match(/<path [^>]*\/>/g);
  assert.equal(paths.length, 113);
  assert.equal(createHash("sha256").update(paths.join("\n")).digest("hex"), PATHS_SHA256);
});

test("the layers of each motion are counted", () => {
  assert.deepEqual(
    Object.fromEntries(["rise", "drift", "bob", "shoot", "twinkle", "frame", "rest", "fade"].map((m) => [m, count(m).length])),
    { rise: 1, drift: 1, bob: 1, shoot: 1, twinkle: 6, frame: 6, rest: 1, fade: 4 },
  );
});
