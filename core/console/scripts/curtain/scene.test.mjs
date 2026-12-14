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
  assert.equal(layers.length, 26);
  for (const { viewBox, style } of layers) {
    for (const n of viewBox.split(" ")) assert.match(n, /^\d+$/, viewBox);
    for (const k of ["--sk-x", "--sk-y", "--sk-w", "--sk-h"]) assert.match(props(style)[k], /^\d+$/, style);
  }
});

test("the seam with the stylesheet: the layers, their modifiers and their properties", () => {
  for (const mod of ["rise", "drift", "shoot", "bob"]) assert.equal(count(mod).length, 1, mod);
  assert.equal(count("twinkle").length, 12);   // seven stars, five fireflies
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
  const MOD = "(?: curtain__layer--(?:rise|fade|frame|rest|twinkle|drift|shoot|bob|life))*";
  const line = new RegExp(`^<svg class="curtain__layer${MOD}" viewBox="\\d+ \\d+ \\d+ \\d+" style="--sk-x:\\d+;--sk-y:\\d+;--sk-w:\\d+;--sk-h:\\d+(?:;--sk-period:[\\d.]+s)?(?:;--sk-at:[\\d.]+s)?" aria-hidden="true">(?:${path})*</svg>$`);
  const lines = scene.split("\n").filter(Boolean);
  assert.equal(lines.length, 26);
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

// The drawing is pinned: these are the paths of the lake redrawn by card 383 (moon, reflection, foreground, clouds, sky), then brought
// into the band a window shows (the lake v2: the milky way, the stars, the far peaks, the boat, the heron, the fireflies). Card 317 renamed
// the vocabulary without moving a pixel; card 383 and the lake v2 moved them on purpose, so the hash is renewed with every deliberate touch-up.
const PATHS_SHA256 = "f6b077c80c4e50381fd67a532cba6b50c6c991015fc6061534bdaab4c09b53ed";

test("the drawing is pinned: the paths, in order, are those of the lake v2", () => {
  const paths = scene.match(/<path [^>]*\/>/g);
  assert.equal(paths.length, 96);
  assert.equal(createHash("sha256").update(paths.join("\n")).digest("hex"), PATHS_SHA256);
});

test("the lake's life, the one an empty lake hides, is the heron, the boat with its rings, the shooting star and every flash: 17 layers, no more", () => {
  assert.equal(count("life").length, 17);
  for (const mod of ["bob", "shoot"]) assert.ok(count(mod).every((l) => l.mods.includes("curtain__layer--life")), mod);
  assert.ok(count("twinkle").every((l) => l.mods.includes("curtain__layer--life")), "twinkle");
  assert.equal(count("life").filter((l) => l.mods.includes("curtain__layer--frame")).length, 2, "the boat's rings");
  assert.equal(count("life").filter((l) => !/--(bob|shoot|twinkle|frame)/.test(l.mods)).length, 1, "the heron");
});

test("the layers of each motion are counted", () => {
  assert.deepEqual(
    Object.fromEntries(["rise", "drift", "bob", "shoot", "twinkle", "frame", "rest", "fade"].map((m) => [m, count(m).length])),
    { rise: 1, drift: 1, bob: 1, shoot: 1, twinkle: 12, frame: 6, rest: 1, fade: 4 },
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

// The pixels a line lights, by row, as runs [from, to] (path `d` is `M x y`, `h w`, `m dx dy`; the roles are pooled).
const runsByRow = (line) => {
  const rows = new Map();
  for (const [, d] of line.matchAll(/<path [^>]*d="([^"]*)"/g)) {
    let x = 0, y = 0;
    for (const [, cmd, a, b] of d.matchAll(/([Mmh])(-?[\d.]+)(?: (-?[\d.]+))?/g)) {
      if (cmd === "M") { x = Number(a); y = Number(b); } else if (cmd === "m") { x += Number(a); y += Number(b); }
      else { (rows.get(y) ?? rows.set(y, []).get(y)).push([x, x + Number(a) - 1]); x += Number(a); }
    }
  }
  for (const [y, runs] of rows) {
    runs.sort((p, q) => p[0] - q[0]);
    const merged = [];
    for (const r of runs) { const l = merged.at(-1); if (l && r[0] <= l[1] + 1) l[1] = Math.max(l[1], r[1]); else merged.push([...r]); }
    rows.set(y, merged);
  }
  return rows;
};

test("383:C2 the four images of the reflection light the same rows, and each streak moves by one pixel at most between two images", () => {
  const images = lineWith("fade").map(runsByRow);
  assert.equal(images.length, 4);
  for (const img of images.slice(1)) assert.deepEqual([...img.keys()].sort((p, q) => p - q), [...images[0].keys()].sort((p, q) => p - q));
  // between two images (the last back to the first), a pixel that changes lies within one pixel of an end of a run of either image: no end moves by more
  for (let f = 0; f < 4; f++) {
    const [from, to] = [images[f], images[(f + 1) % 4]];
    for (const [y, runs] of from) {
      const lit = (rs, x) => rs.some(([a, b]) => a <= x && x <= b);
      const ends = [...runs, ...to.get(y)].flatMap(([a, b]) => [a, b]);
      const [lo, hi] = [Math.min(...ends), Math.max(...ends)];
      for (let x = lo; x <= hi; x++) {
        if (lit(runs, x) === lit(to.get(y), x)) continue;
        assert.ok(ends.some((e) => Math.abs(e - x) <= 1), `image ${f} to ${(f + 1) % 4}, row ${y}, pixel ${x}: a streak moves by more than one pixel`);
      }
    }
  }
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

test("383:C3 the foreground is edged: the last line draws solid haze and solid shine, which the night does not hide", () => {
  const front = sceneLines.at(-1);
  assert.match(front, /<path class="curtain__haze" d=/);
  assert.match(front, /<path class="curtain__shine" d=/);
});
