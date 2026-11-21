import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { RISE_S, curtainArt, curtainHtml } from "./curtain.ts";
const WORDS = { status: "Debussy redémarre…", slow: "C'est plus long que d'habitude…" };

const drawing = readFileSync(new URL("../assets/brand/clair-de-lune.100.txt", import.meta.url), "utf8");

test("the drawing the console ships reads: its images by name, the sky 19 rows, the lake 9, and nothing wider than 100", () => {
  const art = curtainArt(drawing);
  assert.deepEqual([...art.keys()], ["stars", "moon", "earth", "veil", "horizon", "water", ...Array.from({ length: 9 }, (_, n) => `rise.${n}`), ...Array.from({ length: 8 }, (_, n) => `sway.${n}`)]);
  for (const [name, rows] of art) {
    assert.equal(rows.length, /^(stars|moon|earth|veil)$/.test(name) ? 19 : 9, name);
    assert.ok(rows.every((r) => r.length <= 100), `${name}: 100 columns at most`);
  }
});

test("an image starts at its @name line and runs to the next; the rows keep their margin", () => {
  const art = curtainArt("@a\n  x\ny\n@b\nz\n");
  assert.deepEqual([...art], [["a", ["  x", "y"]], ["b", ["z"]]]);
});

const small = curtainArt(drawing);

test("the whole curtain in one string: a pre per image, the scene hidden from assistive technology, one status", () => {
  const html = curtainHtml(small, WORDS);
  assert.equal((html.match(/<pre\b/g) ?? []).length, small.size);
  for (const name of small.keys()) assert.ok(html.includes(`data-image="${name}"`), name);
  const scene = /<div class="curtain__scene"[^>]*>/.exec(html)![0];
  assert.match(scene, /aria-hidden="true"/);
  assert.equal((html.match(/role="status"/g) ?? []).length, 1);
  assert.match(html, /<p class="curtain__status" role="status">Debussy redémarre…<\/p>/);
  assert.match(html, /data-test="curtain"/);
  assert.match(html, /curtain__word[^>]*>debussy</);
  assert.match(html, /curtain__slow[^>]*>C'est plus long que d'habitude…</);
});

test("the sky rises in one block: the moon and its earthshine, between the stars and the veil", () => {
  const html = curtainHtml(small, WORDS);
  const at = (name: string) => html.indexOf(`data-image="${name}"`);
  assert.ok(at("stars") < at("moon") && at("moon") < at("earth") && at("earth") < at("veil"));
  assert.ok(at("veil") < at("horizon") && at("horizon") < at("water") && at("water") < at("rise.0") && at("rise.8") < at("sway.0"));
  assert.match(html, /<div class="curtain__moon" style="--sk-from:[\d.]+%">\s*<pre[^>]*data-image="moon"[\s\S]*?data-image="earth"[\s\S]*?<\/div>/);
});

test("the veil is made of spans, one per run of characters, so that the clouds hide the moon; no other image is", () => {
  const veil = /<pre[^>]*data-image="veil"[^>]*>([\s\S]*?)<\/pre>/.exec(curtainHtml(new Map([["veil", ["a bb", "  ccc"]]]), WORDS))![1]!;
  assert.equal(veil, "<span>a</span> <span>bb</span>\n  <span>ccc</span>");
  const moon = /<pre[^>]*data-image="moon"[^>]*>([\s\S]*?)<\/pre>/.exec(curtainHtml(new Map([["moon", ["a b"]]]), WORDS))![1];
  assert.equal(moon, "a b");
});

test("what the drawing holds is escaped", () => {
  const html = curtainHtml(new Map([["stars", ["<&>"]], ["veil", ["<&>"]]]), WORDS);
  assert.ok(html.includes("&lt;&amp;&gt;"));
  assert.ok(!html.includes("<&"));
});

test("the moon climbs to its place in 2 to 3 seconds, and the reflection sways after that", () => {
  assert.ok(RISE_S >= 2 && RISE_S <= 3, `${RISE_S} s`);
  const html = curtainHtml(small, WORDS);
  const delay = (name: string) => Number(new RegExp(`data-image="${name}" style="--sk-at:([\\d.]+)s`).exec(html)![1]);
  const rises = Array.from({ length: 9 }, (_, n) => delay(`rise.${n}`));
  assert.equal(rises[0], 0);
  rises.forEach((at, n) => n && assert.ok(at >= rises[n - 1]!, `rise.${n} no sooner than rise.${n - 1}`));
  assert.ok(rises[8]! > rises[3]! && rises[8]! < RISE_S, "the last rows come late, before the moon is up");
  for (let k = 0; k < 8; k++) assert.equal(delay(`sway.${k}`), Number((RISE_S + (k * 19) / 8).toFixed(3)));
});

test("the moon starts already risen: a part of it shows over the horizon when the curtain appears, not all of it", () => {
  const rows = small.get("moon")!, top = rows.findIndex((r) => r.trim()), height = rows.length - 1 - [...rows].reverse().findIndex((r) => r.trim()) - top + 1;
  const from = Number(/class="curtain__moon" style="--sk-from:([\d.]+)%/.exec(curtainHtml(small, WORDS))![1]);
  const shown = rows.length - top - (from / 100) * rows.length;   // rows of the moon over the horizon at the start
  assert.ok(shown >= 0.2 * height && shown <= 0.6 * height, `${shown.toFixed(1)} of ${height} rows`);
});

test("the size of the scene is told to the CSS: its columns and its rows", () => {
  assert.match(curtainHtml(small, WORDS), /class="curtain__scene"[^>]*style="--sk-cols:100;--sk-rows:28"/);
});

test("the status says what is going on: a restart by default, what the caller names otherwise, escaped", () => {
  assert.match(curtainHtml(small, WORDS), /role="status">Debussy redémarre…</);
  const html = curtainHtml(small, { ...WORDS, status: "Debussy démarre…" });
  assert.match(html, /<p class="curtain__status" role="status">Debussy démarre…<\/p>/);
  assert.ok(!html.includes("redémarre"));
  assert.match(curtainHtml(small, { ...WORDS, status: "a <b> & c" }), /role="status">a &lt;b&gt; &amp; c</);
});
