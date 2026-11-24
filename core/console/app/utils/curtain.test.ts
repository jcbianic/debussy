import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { curtainHtml } from "./curtain.ts";
const WORDS = { status: "Debussy redémarre…", slow: "C'est plus long que d'habitude…" };
const scene = readFileSync(new URL("../assets/brand/clair-de-lune.svg.txt", import.meta.url), "utf8");

test("the whole curtain in one string: a .curtain, its world hidden from assistive technology and holding the scene as it is", () => {
  const html = curtainHtml(scene, WORDS);
  assert.match(html, /^<div class="curtain" data-test="curtain">/);
  assert.ok(html.includes(`<div class="curtain__world" aria-hidden="true">${scene}</div>`));
});

test("one status, in the cartouche, with the word drawn from the scene's own symbol", () => {
  const html = curtainHtml(scene, WORDS);
  assert.equal((html.match(/role="status"/g) ?? []).length, 1);
  const cartouche = /<div class="curtain__cartouche">[\s\S]*<\/div>/.exec(html)![0];
  assert.match(cartouche, /<svg class="curtain__word" viewBox="0 0 34 8"[^>]*><use href="#curtain-word"\/><\/svg>/);
  assert.match(cartouche, /<p class="curtain__status" role="status">Debussy redémarre…<\/p>/);
  assert.match(cartouche, /<p class="curtain__slow">C'est plus long que d'habitude…<\/p>/);
  assert.ok(html.indexOf("curtain__world") < html.indexOf("curtain__cartouche"));
});

test("the status says what is going on: what the caller names, and nothing of the other words", () => {
  const html = curtainHtml(scene, { ...WORDS, status: "Debussy démarre…" });
  assert.match(html, /role="status">Debussy démarre…</);
  assert.ok(!html.includes("redémarre"));
});

test("the status and the slow line are escaped", () => {
  const html = curtainHtml(scene, { status: "a <b> & c", slow: "<i>" });
  assert.match(html, /role="status">a &lt;b&gt; &amp; c</);
  assert.match(html, /curtain__slow">&lt;i&gt;</);
});
