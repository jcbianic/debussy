// The curtain's drawing is code: the file the console reads is the generator's output, its layers sit on whole pixels, its vocabulary
// (the seam with curtain.css) holds, and it stays light.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { test } from "node:test";
import { OUT } from "./build.mjs";
import { curtainScene } from "./scene.mjs";

const scene = curtainScene();
const layers = [...scene.matchAll(/<svg class="curtain__layer ([^"]*)" viewBox="([^"]*)" style="([^"]*)"/g)]
  .map(([, cls, viewBox, style]) => ({ mods: cls.split(" "), viewBox, style }));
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
  for (const mod of ["moon", "clouds", "shoot", "boat"]) assert.equal(count(mod).length, 1, mod);
  assert.equal(count("twinkle").length, 6);
  for (const l of count("twinkle")) assert.ok(props(l.style)["--sk-period"], l.style);
  assert.equal(count("frame").length, 6);
  for (const l of count("frame")) assert.ok(props(l.style)["--sk-period"] && props(l.style)["--sk-at"], l.style);
  assert.equal(count("rest").length, 1);
  assert.ok(count("rest")[0].mods.includes("curtain__layer--frame"));
  for (const mod of ["back", "mid", "front"]) assert.equal(count(mod).length, 1, mod);
  assert.equal(scene.match(/<div class="curtain__reflection">/g).length, 1);
});

test("every pattern a path fills is in the defs, with the word", () => {
  const defs = scene.slice(0, scene.indexOf("</svg>"));
  assert.match(defs, /^<svg class="curtain__defs"/);
  assert.ok(defs.includes('<symbol id="curtain-word"'));
  const used = new Set([...scene.matchAll(/url\(#([^)]+)\)/g)].map((m) => m[1]));
  assert.ok(used.size > 5);
  for (const id of used) assert.ok(defs.includes(`<pattern id="${id}"`), id);
});

test("the drawing carries no style and no animation, and one svg to a line", () => {
  assert.doesNotMatch(scene, /<style|@keyframes|\sanimation|class="k\d/);
  for (const line of scene.trim().split("\n")) assert.match(line, /^(<svg .*<\/svg>|<\/?div[^>]*>)$/);
});

test("the drawing stays within its weight", () => {
  const bytes = Buffer.byteLength(scene), zipped = gzipSync(scene).length;
  assert.ok(bytes <= 150_000, `${bytes} bytes`);
  assert.ok(zipped <= 38_000, `${zipped} bytes gzipped`);
});
