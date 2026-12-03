import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { carryAnimations, curtainHtml } from "./curtain.ts";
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

test("the shell draws the 120 patterns (8 roles, 15 levels) and the word, not the scene", () => {
  const html = curtainHtml(scene, WORDS);
  const ids = [...html.matchAll(/<pattern id="(curtain-d[a-z]+-\d+)"/g)].map((m) => m[1]);
  assert.equal(ids.length, 120);
  assert.equal(new Set(ids).size, 120);
  for (const role of ["night", "haze", "ink", "shine", "moon", "accent", "star", "sea"]) {
    for (let level = 1; level <= 15; level++) assert.ok(ids.includes(`curtain-d${role}-${level}`), `${role} ${level}`);
  }
  assert.equal((html.match(/<symbol id="curtain-word" viewBox="0 0 34 8">/g) ?? []).length, 1);
  assert.ok(html.indexOf("curtain__defs") < html.indexOf("curtain__world"));
});

test("every pattern the scene fills is drawn by the shell", () => {
  const html = curtainHtml(scene, WORDS);
  const used = new Set([...scene.matchAll(/url\(#([^)]+)\)/g)].map((m) => m[1]));
  assert.ok(used.size > 5);
  for (const id of used) assert.ok(html.includes(`<pattern id="${id}"`), id);
});

test("a pattern lights the cells of the 8x8 Bayer matrix under 4 x its level", () => {
  const html = curtainHtml("", WORDS);
  // level 1 of 16 lights 4 cells of 64 (thresholds 0..3); level 15 lights 60. Each lit cell is a 1-pixel run on the row's middle.
  const cells = (id: string) => {
    const d = new RegExp(`<pattern id="${id}"[^>]*><path class="[^"]*" d="([^"]*)"`).exec(html)![1]!;
    return [...d.matchAll(/M\d+ \d+\.5h(\d+)/g)].reduce((n, m) => n + Number(m[1]), 0);
  };
  assert.equal(cells("curtain-dnight-1"), 4);
  assert.equal(cells("curtain-dnight-8"), 32);
  assert.equal(cells("curtain-dsea-15"), 60);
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

// The motion is read from the stylesheet as text: it is declared once, in the block that applies only without a preference for less.
const css = readFileSync(new URL("../assets/css/components/curtain.css", import.meta.url), "utf8");
const START = "@media (prefers-reduced-motion: no-preference) {";

/** The text of the `no-preference` block (its braces balanced), and what lies outside it. */
function split(text: string): { motion: string; rest: string } {
  const from = text.indexOf(START);
  assert.ok(from >= 0, "the motion lives in one @media (prefers-reduced-motion: no-preference) block");
  let depth = 0;
  let to = from + START.length - 1;
  for (let i = to; i < text.length; i++) {
    if (text[i] === "{") depth++;
    if (text[i] === "}" && --depth === 0) { to = i; break; }
  }
  return { motion: text.slice(from, to + 1), rest: text.slice(0, from) + text.slice(to + 1) };
}

/** Every `selector { body }` of a flat stylesheet, comments out (the keyframes' inner blocks are read as rules too: fine here). */
function rules(text: string): { selector: string; body: string }[] {
  const flat = text.replace(/\/\*[\s\S]*?\*\//g, "");
  return [...flat.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ selector: m[1]!.trim(), body: m[2]! }));
}

test("every translation lands on whole pixels of the scene: 0, or a whole number of --sk-px", () => {
  const { motion } = split(css);
  const moves = [...motion.matchAll(/(?:^|[\s;{])(?:translate|transform)\s*:\s*([^;}]+)/g)].map((m) => m[1]!);
  assert.ok(moves.length >= 10, `the keyframes translate (found ${moves.length})`);
  for (const move of moves) {
    // take out the whole-pixel values and the functions that carry them: nothing numeric may remain
    const left = move.replace(/-?calc\(-?\d+ \* var\(--sk-px\)\)/g, "").replace(/translate[XY]?\(|[(),\s]|\b0\b/g, "");
    assert.equal(left, "", `a translation between two pixels: ${move}`);
  }
});

test("every animation of a layer steps: never a position between two pixels", () => {
  const layers = rules(css).filter((r) => /curtain__layer/.test(r.selector) && /(^|[\s;])animation\s*:/.test(r.body));
  assert.ok(layers.length >= 6, `the layers that move are declared (found ${layers.length})`);
  for (const r of layers) {
    const decl = /(?:^|[\s;])animation\s*:([^;]*)/.exec(r.body)![1]!;
    assert.match(decl, /steps\(|step-end/, `${r.selector} animates smoothly: ${decl}`);
  }
});

test("outside the no-preference block, no layer animates: reduced motion shows the still image with no rule to undo", () => {
  const { rest } = split(css);
  for (const r of rules(rest)) {
    if (/curtain__layer/.test(r.selector)) {
      assert.ok(!/animation/.test(r.body), `${r.selector} animates outside the no-preference block`);
    }
  }
});

test("only the layers that move are promoted to a layer of their own", () => {
  const promoted = rules(css).filter((r) => /will-change/.test(r.body)).map((r) => r.selector).join(" ");
  assert.match(promoted, /--rise/);
  assert.match(promoted, /--drift/);
  assert.match(promoted, /--bob/);
  assert.match(promoted, /--shoot/);
  assert.ok(!/--frame|--twinkle|--fade/.test(promoted));
});

test("the slow line grows the cartouche by a line, 8 s after the delay, and the failed state swaps the cartouches", async () => {
  const { readFileSync } = await import("node:fs");
  const css = readFileSync(new URL("../assets/css/components/curtain.css", import.meta.url), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  assert.match(css, /\.curtain__slow\s*{[^}]*animation:[^;}]*curtain-grow[^;}]*calc\(var\(--sk-curtain-lag\) \+ 8s\)/);
  assert.match(css, /@keyframes curtain-grow\s*{[^}]*max-height:\s*0/);
  assert.match(css, /\.curtain-host\[data-state="failed"\] \.curtain \.curtain__cartouche\s*{[^}]*display:\s*none/);
  assert.match(css, /\.curtain-host\[data-state="failed"\] \.curtain__world\s*{[^}]*opacity:\s*0\.45/);
  assert.match(css, /\.curtain,\s*\.curtain-failed,\s*\.curtain-door\s*{[^}]*--sk-px/);
});

test("up: the entry fade and its delay are cancelled, the waiting cartouche gives way to the door, the scene neither pauses nor dims", () => {
  const flat = css.replace(/\/\*[\s\S]*?\*\//g, "");
  assert.match(flat, /\.curtain-host\[data-state="up"\] \.curtain\s*{[^}]*animation:\s*none/);
  assert.match(flat, /\.curtain-host\[data-state="up"\] \.curtain\s*{[^}]*--sk-curtain-lag:\s*0s/);
  assert.match(flat, /\.curtain-host\[data-state="up"\] \.curtain \.curtain__cartouche\s*{[^}]*display:\s*none/);
  assert.match(flat, /\.curtain,\s*\.curtain-failed,\s*\.curtain-door\s*{[^}]*--sk-px/);
  assert.match(flat, /\.curtain-door\s*{[^}]*width:\s*min\(calc\(100vw - 32px\), calc\(19rem \+ 18 \* var\(--sk-px\)\)\)/);
  for (const r of rules(css)) {
    if (/data-state="up"/.test(r.selector)) {
      assert.ok(!/animation-play-state|opacity/.test(r.body), `up neither pauses nor dims: ${r.selector}`);
    }
  }
});

test("the scene's animations take the oldest start the template's had, so the moon does not start again", () => {
  const scene = [{ startTime: 900 as number | null }, { startTime: 950 as number | null }];
  carryAnimations([{ startTime: 400 }, { startTime: 250 }, { startTime: null }], scene);
  assert.deepEqual(scene.map((a) => a.startTime), [250, 250]);
});

test("a template with no animation started, or none at all, changes nothing", () => {
  const scene = [{ startTime: 900 as number | null }];
  carryAnimations([], scene);
  carryAnimations([{ startTime: null }], scene);
  assert.equal(scene[0]!.startTime, 900);
});
