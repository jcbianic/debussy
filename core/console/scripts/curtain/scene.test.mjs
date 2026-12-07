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

// The drawing is pinned: these are the paths of the lake redrawn by card 383 (moon, reflection, foreground, clouds, sky). Card 317 renamed
// the vocabulary without moving a pixel; card 383 moved them on purpose, so the hash is renewed with every deliberate touch-up.
const PATHS_SHA256 = "cab434fceeb8a829b93bd786489822236b45aa0f11770770a37364e00b7a85b3";

test("the drawing is pinned: the paths, in order, are those of the lake of card 383", () => {
  const paths = scene.match(/<path [^>]*\/>/g);
  assert.equal(paths.length, 90);
  assert.equal(createHash("sha256").update(paths.join("\n")).digest("hex"), PATHS_SHA256);
});

test("the layers of each motion are counted", () => {
  assert.deepEqual(
    Object.fromEntries(["rise", "drift", "bob", "shoot", "twinkle", "frame", "rest", "fade"].map((m) => [m, count(m).length])),
    { rise: 1, drift: 1, bob: 1, shoot: 1, twinkle: 6, frame: 6, rest: 1, fade: 4 },
  );
});

// Card 383: the intent of the redrawing, kept from one touch-up to the next. One line of the scene is one layer.
const sceneLines = scene.split("\n").filter(Boolean);
const lineWith = (mod) => sceneLines.filter((l) => l.startsWith(`<svg class="curtain__layer`) && l.split(" viewBox")[0].includes(`curtain__layer--${mod}`));
const levels = (line, role) => [...line.matchAll(new RegExp(`curtain-d${role}-(\\d+)\\)`, "g"))].map((m) => Number(m[1]));

test("383:C1 the moon's crescent is one flat, with no dither of moon or sea", () => {
  const [rise] = lineWith("rise");
  assert.doesNotMatch(rise, /curtain-d(?:moon|sea)-/);
});

test("383:C2 the four images of the reflection light the same rows", () => {
  const rowsOf = (line) => {
    const rows = new Set();
    for (const [, d] of line.matchAll(/<path class="[^"]*" d="([^"]*)"/g)) {
      let y = 0;
      for (const [, cmd, a, b] of d.matchAll(/([Mmhv])(-?\d+)(?: (-?\d+))?/g)) {
        if (cmd === "M") { y = Number(b); rows.add(y); }
        else if (cmd === "m") { y += Number(b); rows.add(y); }
      }
    }
    return [...rows].sort((p, q) => p - q);
  };
  const images = lineWith("fade").map(rowsOf);
  assert.equal(images.length, 4);
  for (const img of images.slice(1)) assert.deepEqual(img, images[0]);
});

test("383:C4 the clouds are veils: never solid, dithered at 10/16 at most", () => {
  const [drift] = lineWith("drift");
  assert.doesNotMatch(drift, /<path class="curtain__haze"/);
  assert.ok(levels(drift, "haze").every((n) => n <= 10), "a haze level above 10");
});

test("383:C5 the sky has no grain under level 3", () => {
  const sky = sceneLines[0];
  assert.doesNotMatch(sky, /curtain-dhaze-[12]\)/);
});
