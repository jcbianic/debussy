import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { CLAIR_DE_LUNE, ROOM, WIDE, carryAnimations, coldCurtain, curtainHtml, nameHtml, sceneOr } from "./curtain.ts";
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

const LISTEN = { label: "Clair de lune — Debussy", where: "(Spotify, nouvel onglet)" };

test("without a listening line, the curtain names no track and no Spotify (the cold start is unchanged)", () => {
  const html = curtainHtml(scene, WORDS);
  assert.ok(!html.includes("curtain__listen"));
  assert.ok(!/spotify/i.test(html));
});

test("with a listening line: one link, in the cartouche after the slow line, to the track in a new tab", () => {
  const html = curtainHtml(scene, { ...WORDS, listen: LISTEN });
  assert.equal((html.match(/<a /g) ?? []).length, 1);
  const cartouche = /<div class="curtain__cartouche">[\s\S]*<\/div>/.exec(html)![0];
  const link = /<a class="curtain__listen"[^>]*>[\s\S]*?<\/a>/.exec(cartouche)![0];
  assert.ok(cartouche.indexOf("curtain__slow") < cartouche.indexOf("curtain__listen"));
  assert.ok(link.includes(`href="${CLAIR_DE_LUNE.track}"`));
  assert.equal(CLAIR_DE_LUNE.track, "https://open.spotify.com/track/06FOI8vMw8ch8oNmWssBsi");
  assert.ok(link.includes('target="_blank"') && link.includes('rel="noopener noreferrer"'));
  assert.ok(link.includes('data-test="curtain-listen"'));
  assert.ok(link.includes("<span>Clair de lune — Debussy</span>"));
  assert.ok(link.includes('<span class="curtain__hidden"> (Spotify, nouvel onglet)</span>'));
  assert.ok(!html.includes("<iframe"));
});

test("the listening line's label and mention are escaped", () => {
  const html = curtainHtml(scene, { ...WORDS, listen: { label: "<i>", where: "<b>" } });
  assert.match(html, /<span>&lt;i&gt;<\/span>/);
  assert.match(html, /> &lt;b&gt;<\/span>/);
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
  const css = readFileSync(new URL("../assets/css/components/curtain.css", import.meta.url), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  assert.match(css, /\.curtain__slow\s*{[^}]*animation:[^;}]*curtain-grow[^;}]*calc\(var\(--sk-curtain-lag\) \+ 8s\)/);
  assert.match(css, /@keyframes curtain-grow\s*{[^}]*max-height:\s*0/);
  assert.match(css, /\.curtain-host\[data-state="failed"\] \.curtain \.curtain__cartouche\s*{[^}]*display:\s*none/);
  assert.match(css, /\.curtain-host\[data-state="failed"\] \.curtain__world\s*{[^}]*opacity:\s*0\.45/);
  assert.match(css, /\.curtain,\s*\.curtain-failed,\s*\.curtain-door,\s*\.curtain-music\s*{[^}]*--sk-px/);
});

test("up: the entry fade and its delay are cancelled, the waiting cartouche gives way to the door, the scene neither pauses nor dims", () => {
  const flat = css.replace(/\/\*[\s\S]*?\*\//g, "");
  assert.match(flat, /\.curtain-host\[data-state="up"\] \.curtain\s*{[^}]*animation:\s*none/);
  assert.match(flat, /\.curtain-host\[data-state="up"\] \.curtain\s*{[^}]*--sk-curtain-lag:\s*0s/);
  assert.match(flat, /\.curtain-host\[data-state="up"\] \.curtain \.curtain__cartouche\s*{[^}]*display:\s*none/);
  assert.match(flat, /\.curtain,\s*\.curtain-failed,\s*\.curtain-door,\s*\.curtain-music\s*{[^}]*--sk-px/);
  assert.match(flat, /\.curtain-door\s*{[^}]*width:\s*var\(--sk-door\)/);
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

// --- the kept scene (card 317, T3) ---

const layer = (inner: string, attrs = 'class="curtain__layer"') =>
  `<svg ${attrs} viewBox="0 0 480 300" style="--sk-x:0;--sk-y:0;--sk-w:480;--sk-h:300" aria-hidden="true">${inner}</svg>`;
const ok = layer('<path class="curtain__moon" d="M1 1h4"/>');

test("sceneOr: the lake is a scene, as it is", () => {
  assert.equal(sceneOr(scene), scene);
});

test("sceneOr: a layer may be marked `life`, once", () => {
  const life = layer('<path class="curtain__moon" d="M1 1h4"/>', 'class="curtain__layer curtain__layer--bob curtain__layer--life"');
  assert.equal(sceneOr(life), `${life}\n`);
});

test("sceneOr: five hostile cases give nothing (the lake)", () => {
  for (const bad of [
    layer("<script>alert(1)</script>"),
    layer('<path class="curtain__moon" onload="x()" d="M1 1"/>'),
    layer('<path style="fill:url(https://evil/x)" d="M1 1"/>'),
    layer('<path class="curtain__moon" d="M1 1&#x3c;"/>'),
    "not a layer at all",
  ]) assert.equal(sceneOr(bad), null, bad);
  assert.equal(sceneOr(`${ok}\n${layer("<script/>")}`), null, "one bad line refuses the whole scene");
});

test("sceneOr: nothing, too heavy, too many layers, non-ASCII: the lake", () => {
  assert.equal(sceneOr(""), null);
  assert.equal(sceneOr(Array(33).fill(ok).join("\n")), null);
  assert.equal(sceneOr(Array(32).fill(ok).join("\n")) === null, false);
  assert.equal(sceneOr(ok.replace("M1 1h4", "M1 1h4é")), null);
  assert.equal(sceneOr(layer(`<path class="curtain__moon" d="M${"1".repeat(600 * 1024)}"/>`)), null);
});

test("sceneOr: a newline or a quote hidden in a value is refused", () => {
  assert.equal(sceneOr(ok.replace('d="M1 1h4"', 'd="M1\n1"')), null);
  assert.equal(sceneOr(layer("", 'class="curtain__layer" onclick="x"')), null);
  assert.equal(sceneOr(layer("", 'class="curtain__layer curtain__layer--evil"')), null);
});

// The cold-start template, run as the browser runs it: the script is serialised with toString(), so it must live alone.
const BOTH = {
  fr: { status: "{name} démarre…", slow: "C'est plus long que d'habitude…", by: "propulsé par Debussy v{version}" },
  en: { status: "{name} is starting…", slow: "It takes longer than usual…", by: "powered by Debussy v{version}" },
};
function cold(kept: string | null | "throws", words: Parameters<typeof coldCurtain>[1] = BOTH) {
  document.body.innerHTML = coldCurtain(scene, words);
  const store = { getItem: (k: string) => { if (kept === "throws") throw new Error("denied"); return k === "debussy-curtain-kept" ? kept : null; } };
  const real = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
  Object.defineProperty(globalThis, "localStorage", { value: store, configurable: true });
  try {
    for (const s of document.body.querySelectorAll("script")) new Function(s.textContent!)();
  } finally {
    if (real) Object.defineProperty(globalThis, "localStorage", real); else delete (globalThis as { localStorage?: unknown }).localStorage;
  }
  return document.querySelector(".curtain__world")!.innerHTML;
}
const kept = (s: string) => JSON.stringify({ v: 1, scene: s, name: "Medicis", version: "1.0", language: "fr" });

test("coldCurtain: without a kept curtain, or with an unreadable one, the lake stays", () => {
  const lake = cold(null);
  assert.ok(lake.includes("curtain-dhaze-1"));
  assert.equal(cold("{not json"), lake);
  assert.equal(cold("throws"), lake);
  assert.equal(cold(JSON.stringify({ v: 2, scene: ok })), lake);
});

test("coldCurtain: a kept scene replaces the lake, a hostile one does not", () => {
  const drawn = cold(kept(ok));
  assert.ok(drawn.includes("curtain__moon") && !drawn.includes("curtain-dhaze-1"));
  const lake = cold(null);
  assert.equal(cold(kept(layer("<script>alert(1)</script>"))), lake);
});

// --- the cartouche names the instance (card 317, T4) ---

// The name in pixels, as the cartouche draws it (`nameHtml`): the svg, or null where it falls back to text or to the word « debussy ».
const pixelWord = (name: string): string | null => { const html = name ? nameHtml(name) : ""; return html.startsWith('<svg class="curtain__word"') ? html : null; };

test("pixelWord: « Medicis » is a path on the scene's grid, sized to its letters", () => {
  const svg = pixelWord("Medicis")!;
  assert.match(svg, /^<svg class="curtain__word" viewBox="0 0 \d+ 8" style="--sk-ww:\d+" aria-hidden="true"><path d="M[Mh\d. ]+"\/><\/svg>$/);
  assert.equal(pixelWord("medicis"), svg, "the name is lower-cased");
});

test("pixelWord: 12 signs fit, 13 do not, a letter the font lacks does not, nothing is nothing", () => {
  assert.ok(pixelWord("abcdefghijkl"));
  assert.equal(pixelWord("abcdefghijklm"), null);
  assert.equal(pixelWord("Médicis"), null);
  assert.equal(pixelWord("<b>"), null);
  assert.ok(pixelWord("my-box x"));
  assert.equal(pixelWord(""), null);
});

test("the cartouche names the instance: its word, then under a rule the mention, both escaped", () => {
  const html = curtainHtml(scene, { ...WORDS, name: "Medicis", by: "propulsé par Debussy v0.4.2" });
  const cartouche = /<div class="curtain__cartouche">[\s\S]*<\/div>\s*<\/div>/.exec(html)![0];
  assert.ok(!cartouche.includes("#curtain-word"));
  assert.match(cartouche, /<svg class="curtain__word" viewBox="0 0 \d+ 8" style="--sk-ww:\d+"/);
  assert.match(cartouche, /<p class="curtain__by"><span class="curtain__by-name">Medicis · <\/span>propulsé par Debussy v0\.4\.2<\/p>/);
  assert.ok(cartouche.indexOf("curtain__status") < cartouche.indexOf("curtain__by"));
  const hostile = curtainHtml(scene, { ...WORDS, name: "<i>&x", by: "<b> & v" });
  assert.match(hostile, /<p class="curtain__name" aria-hidden="true">&lt;i&gt;&amp;x<\/p>/);
  assert.match(hostile, /&lt;b&gt; &amp; v<\/p>/);
  assert.ok(!/<i>|<b>/.test(hostile));
});

test("a name too long for pixels falls back to text; without an instance, the word « debussy » and no mention", () => {
  const long = curtainHtml(scene, { ...WORDS, name: "a-very-long-instance-name", by: "x" });
  assert.match(long, /<p class="curtain__name" aria-hidden="true">a-very-long-instance-name<\/p>/);
  const none = curtainHtml(scene, WORDS);
  assert.ok(none.includes('<use href="#curtain-word"/>'));
  assert.ok(!none.includes("curtain__by") && !none.includes("curtain__name"));
});

test("coldCurtain: a kept curtain names the instance, in the kept language, English included", () => {
  cold(JSON.stringify({ v: 1, scene: null, name: "Medicis", version: "0.4.2", language: "en" }));
  assert.equal(document.querySelector(".curtain__status")!.textContent, "Medicis is starting…");
  assert.match(document.querySelector(".curtain__by")!.textContent!, /powered by Debussy v0\.4\.2/);
  assert.equal(document.querySelector(".curtain__slow")!.textContent, "It takes longer than usual…");
  assert.ok(document.querySelector(".curtain__word path"));
  assert.ok(!document.querySelector("#curtain-word + *, .curtain__word use"));
});

test("coldCurtain: French by default, and a name that does not draw is text, set as text", () => {
  cold(JSON.stringify({ v: 1, scene: null, name: "<img src=x onerror=alert(1)>", version: "1", language: "xx" }));
  assert.equal(document.querySelector(".curtain__status")!.textContent, "<img src=x onerror=alert(1)> démarre…");
  assert.equal(document.querySelector(".curtain__name")!.textContent, "<img src=x onerror=alert(1)>");
  assert.equal(document.querySelector(".curtain img"), null);
  assert.match(document.querySelector(".curtain__by")!.textContent!, /propulsé par Debussy v1/);
});

test("coldCurtain: no name kept, no mention and the word « debussy »; a corrupt name is ignored", () => {
  cold(JSON.stringify({ v: 1, scene: null, name: null, version: "1", language: "en" }));
  assert.equal(document.querySelector(".curtain__by"), null);
  assert.equal(document.querySelector(".curtain__status")!.textContent, "Debussy is starting…");
  cold(JSON.stringify({ v: 1, scene: null, name: { x: 1 }, version: 3, language: "fr" }));
  assert.equal(document.querySelector(".curtain__by"), null);
});

test("the mention reads in the status colour, the rule is the haze, and the name is text alone on a low window", () => {
  const flat = css.replace(/\/\*[\s\S]*?\*\//g, "");
  assert.match(flat, /\.curtain__by\s*{[^}]*border-top:[^;}]*var\(--sk-curtain-haze\)/);
  assert.match(flat, /\.curtain__by\s*{[^}]*color:\s*var\(--sk-curtain-status\)/);
  assert.match(flat, /\.curtain__name\s*{[^}]*overflow-wrap:\s*anywhere/);
  assert.match(flat, /@media \(max-height: 520px\)\s*{[^}]*\.curtain__word[^}]*display:\s*none/);
});

test("the door's music is scaled, coloured in both modes, and its offline fallback is held by two rules", async () => {
  const read = (f: string) => readFileSync(new URL(f, import.meta.url), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  const layout = read("../assets/css/components/curtain.css");
  assert.match(layout, /@supports not[^{]*{\s*[^{]*\.curtain-music[^{]*{/);
  const palette = read("../assets/css/theme/curtain.css");
  assert.match(palette, /^\s*\.curtain[^{]*\.curtain-music\s*{/m);
  assert.match(palette, /html\.dark \.curtain[^{]*html\.dark \.curtain-music\s*{/);
  assert.match(layout, /\.curtain-music:not\(\[data-ready\]\) \.curtain-music__player\s*{[^}]*visibility:\s*hidden/);
  assert.match(layout, /\.curtain-music\[data-ready\] \.curtain__listen\s*{[^}]*display:\s*none/);
});

test("one query says where the door's music has room, and the CSS beside the door reads its wide part", () => {
  const flat = css.replace(/\/\*[\s\S]*?\*\//g, "");
  assert.ok(ROOM.startsWith(`${WIDE}, `), "ROOM is the wide windows, then the tall and narrow ones");
  assert.equal(ROOM.slice(WIDE.length + 2), "(max-width: 960px) and (min-height: 660px) and (max-height: 864px), (min-height: 900px)");
  assert.ok(flat.includes(`@media ${WIDE} {`), "the CSS places the player beside the door under WIDE");
  assert.match(flat, /@media \(min-width: 1180px\) and \(max-height: 520px\)\s*{[^}]*\.curtain-music[^}]*bottom:\s*4vh/);
});

test("beside the door, the player never leaves the window: in every window WIDE matches, its right edge keeps 16 px", () => {
  // The scale (--sk-px) grows with the window's height as well as its width: ceil(max(w / 480, h / 432)), 2 at least. The door is 19rem + 18 px wide, the player
  // as wide, at 8 px from the door's right side; one px is the smallest whole number of pixels per pixel of the scene.
  const clauses = WIDE.split(", ").map((c) => ({ minW: Number(/min-width: (\d+)px/.exec(c)![1]), maxH: Number(/max-height: (\d+)px/.exec(c)![1]) }));
  let checked = 0;
  for (let w = 1100; w <= 3200; w += 7) for (let h = 300; h <= 2200; h += 11) {
    if (!clauses.some((c) => w >= c.minW && h <= c.maxH)) continue;
    const px = Math.max(2, Math.ceil(Math.max(w / 480, h / 432)));
    const door = Math.min(w - 32, 19 * 16 + 18 * px);
    const right = w / 2 + door / 2 + 8 * px + door;
    assert.ok(right <= w - 16, `${w}x${h}: the player's right edge is at ${right}, the window ends at ${w}`);
    checked++;
  }
  assert.ok(checked > 10000, `the grid covers the wide windows (${checked})`);
  // and the two windows a review named are not wide: they get the player above the moon
  const wide = (w: number, h: number) => clauses.some((c) => w >= c.minW && h <= c.maxH);
  assert.equal(wide(1180, 1300), false);
  assert.equal(wide(1200, 1800), false);
  assert.equal(wide(1280, 800), true);
});

test("the door's width is written once, as --sk-door", () => {
  const flat = css.replace(/\/\*[\s\S]*?\*\//g, "");
  assert.equal([...flat.matchAll(/19rem \+ 18 \* var\(--sk-px\)/g)].length, 1);
  assert.match(flat, /--sk-door:\s*min\(calc\(100vw - 32px\), calc\(19rem \+ 18 \* var\(--sk-px\)\)\)/);
});

test("with no player, the listening line is out of the flow, under the door: the door does not move", () => {
  const flat = css.replace(/\/\*[\s\S]*?\*\//g, "");
  assert.match(flat, /\.curtain-door \.curtain__listen--door\s*{[^}]*position:\s*absolute[^}]*top:\s*calc\(100% \+/);
});
