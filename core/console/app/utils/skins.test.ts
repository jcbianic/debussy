import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DEFAULT_SKIN, MODES, SKINS, isSkin, modeOr, skinOr } from "./skins.ts";

const css = (path: string) => readFileSync(new URL(`../assets/css/${path}`, import.meta.url), "utf8");

/** A skin's tokens in each mode: the light one (`html[data-skin]`), and the dark one, which overrides it (`html.dark[data-skin]`). */
function skinModes(id: string) {
  const own: Record<string, Record<string, string>> = {};
  for (const [, dark, of, body = ""] of css(`theme/skins/${id}.css`).matchAll(/^html(\.dark)?\[data-skin="([^"]*)"\]\s*\{([^}]*)\}/gm)) {
    assert.equal(of, id, `${id}: its file dresses no other skin`);
    const declared = body.replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/(--sk-[a-z0-9-]+)\s*:\s*([^;]+);/g);
    own[dark ? "dark" : "light"] = Object.fromEntries([...declared].map(([, name = "", value = ""]) => [name, value.trim()]));
  }
  const light = own.light ?? {}, dark = own.dark ?? {};
  return { light, dark, both: { light, dark: { ...light, ...dark } } };
}

/** WCAG's contrast ratio of two #rrggbb colours. */
function contrast(a: string, b: string) {
  const luminance = (hex: string) => {
    const [r = 0, g = 0, bl = 0] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * bl;
  };
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number];
  return (hi + 0.05) / (lo + 0.05);
}

test("every skin has an id and a label, and the default is one of them", () => {
  assert.ok(SKINS.length >= 2);
  for (const s of SKINS) assert.ok(s.id && s.label);
  assert.ok(isSkin(DEFAULT_SKIN));
});

test("every skin is imported by the theme and declares the default skin's tokens, in both modes", () => {
  const main = css("main.css");
  const reference = skinModes(DEFAULT_SKIN);
  for (const { id } of SKINS) {
    assert.ok(main.includes(`@import "./theme/skins/${id}.css";`), `${id}: imported by main.css`);
    const skin = skinModes(id);
    assert.deepEqual(Object.keys(skin.light).sort(), Object.keys(reference.light).sort(), `${id}: its light mode`);
    assert.deepEqual(Object.keys(skin.dark).sort(), Object.keys(reference.dark).sort(), `${id}: its dark mode`);
  }
});

/** What the console draws on what: its text, and its marks (a role's colour, what is drawn on a tint, a border). */
const TEXT = [
  ...["ink", "ink2", "ink3"].flatMap((ink) => ["ground", "surface", "raised"].map((on) => [ink, on])),
  ["ink2", "sunk"], ["accent", "surface"], ["on-accent", "accent"], ["ok", "surface"], ["warn", "surface"], ["bad", "surface"], ["info", "surface"],
  ["rail-ink", "rail-bg"], ["rail-ink2", "rail-bg"], ["rail-warn", "rail-bg"],
];
const MARKS = [
  ...["director", "none", "1", "2", "3", "4", "5", "6", "7"].map((r) => [`role-${r}`, "surface"]),
  ...["red", "orange", "yellow", "green", "teal", "blue", "violet", "pink"].map((t) => ["tint-on", `tint-${t}`]),
];

/** Asserts that every pair reads at `least` at least, in both modes of the skin. */
function assertReads(id: string, pairs: string[][], least: number) {
  for (const [mode, tokens] of Object.entries(skinModes(id).both)) {
    for (const [fg = "", bg = ""] of pairs) {
      const ratio = contrast(tokens[`--sk-${fg}`] ?? "", tokens[`--sk-${bg}`] ?? "");
      assert.ok(ratio >= least, `${id} (${mode}): ${fg} on ${bg} is ${ratio.toFixed(2)}, under ${least}`);
    }
  }
}

test("every skin's text reads on what it is drawn on, in both modes (WCAG AA; 3:1 for a role's or a tint's colour)", () => {
  for (const { id } of SKINS) {
    assertReads(id, TEXT, 4.5);
    assertReads(id, MARKS, 3);
  }
});

test("the skin Contraste is made for it: its text at 7:1 (WCAG AAA), its marks at 4.5:1, its borders at 3:1", () => {
  assert.ok(isSkin("contraste"));
  assertReads("contraste", TEXT, 7);
  assertReads("contraste", MARKS, 4.5);
  assertReads("contraste", [["line2", "surface"], ["line2", "ground"]], 3);
});

test("only a known id is a skin", () => {
  assert.equal(isSkin("partition"), true);
  assert.equal(isSkin("nope"), false);
  assert.equal(isSkin(undefined), false);
});

test("an unknown remembered value falls back to the default skin", () => {
  assert.equal(skinOr("partition"), "partition");
  assert.equal(skinOr("gone"), DEFAULT_SKIN);
  assert.equal(skinOr(null), DEFAULT_SKIN);
});

test("the mode is the system's, light or dark; anything else is the system's", () => {
  assert.deepEqual(MODES.map((m) => m.id), ["system", "light", "dark"]);
  assert.equal(modeOr("dark"), "dark");
  assert.equal(modeOr("sepia"), "system");
  assert.equal(modeOr(undefined), "system");
});
