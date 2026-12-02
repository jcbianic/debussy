import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DEFAULT_PALETTE, DEFAULT_STYLE, FONTS, MODES, PALETTES, STYLES, appearanceFrom, isLibrary, isPalette, isStyle, legacySkin, libraryId, modeOr, paletteHead, paletteOr, styleHead, styleOr, type PulledPalette, type PulledStyle } from "./appearance.ts";

const css = (path: string) => readFileSync(new URL(`../assets/css/${path}`, import.meta.url), "utf8");

/** The tokens a block of a CSS file declares, its comments aside. */
const declared = (body: string) =>
  Object.fromEntries([...body.replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/(--sk-[a-z0-9-]+)\s*:\s*([^;]+);/g)].map(([, name = "", value = ""]) => [name, value.trim()]));

/** A palette's tokens in each mode: the light one (`html[data-palette]`), and the dark one, which overrides it (`html.dark[data-palette]`). */
function paletteModes(id: string) {
  const own: Record<string, Record<string, string>> = {};
  for (const [, dark, of, body = ""] of css(`theme/palettes/${id}.css`).matchAll(/^html(\.dark)?\[data-palette="([^"]*)"\]\s*\{([^}]*)\}/gm)) {
    assert.equal(of, id, `${id}: its file dresses no other palette`);
    own[dark ? "dark" : "light"] = declared(body);
  }
  const light = own.light ?? {}, dark = own.dark ?? {};
  return { light, dark, both: { light, dark: { ...light, ...dark } } };
}

/** A style's tokens: one block, `html[data-style]`, the same in both modes. */
function styleTokens(id: string) {
  const file = css(`theme/styles/${id}.css`);
  const blocks = [...file.matchAll(/^html[^{]*\{([^}]*)\}/gm)];
  assert.equal(blocks.length, 1, `${id}: one block, for both modes`);
  assert.ok(file.includes(`html[data-style="${id}"] {`), `${id}: its file dresses its own style`);
  return declared(blocks[0]?.[1] ?? "");
}

type Rgba = [number, number, number, number];

/** A colour as a palette writes it: #rrggbb, or rgb(r g b / a), which may be translucent. */
function rgba(value: string): Rgba {
  const hex = /^#([0-9a-f]{6})$/i.exec(value)?.[1];
  if (hex) return [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16)).concat(1) as Rgba;
  const [, r = "", g = "", b = "", a = "1"] = /^rgba?\(\s*([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)(?:\s*[/,]\s*([\d.]+))?\s*\)$/.exec(value) ?? [];
  assert.ok(r, `not a colour: ${value}`);
  return [Number(r), Number(g), Number(b), Number(a)];
}

/** What is seen of a colour laid over an opaque one. */
const over = ([r, g, b, a]: Rgba, [R, G, B]: Rgba): Rgba => [r * a + R * (1 - a), g * a + G * (1 - a), b * a + B * (1 - a), 1];

/** WCAG's contrast ratio of a colour on another, both laid over the ground (a translucent panel shows the ground through it). */
function contrast(fg: string, bg: string, ground: string) {
  const luminance = ([r, g, b]: Rgba) => {
    const [lr = 0, lg = 0, lb = 0] = [r, g, b].map((c) => c / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * lr + 0.7152 * lg + 0.0722 * lb;
  };
  const seenBg = over(rgba(bg), rgba(ground));
  const [hi, lo] = [luminance(over(rgba(fg), seenBg)), luminance(seenBg)].sort((x, y) => y - x) as [number, number];
  return (hi + 0.05) / (lo + 0.05);
}

test("every palette and every style has an id and a label, and the defaults are among them", () => {
  assert.ok(PALETTES.length >= 2 && STYLES.length >= 2);
  for (const x of [...PALETTES, ...STYLES]) assert.ok(x.id && x.label && x.hint);
  assert.ok(isPalette(DEFAULT_PALETTE) && isStyle(DEFAULT_STYLE));
});

/** What every palette declares, in its light mode: written out, so that a token the default palette forgets is not forgiven to the others. */
const PALETTE_TOKENS = [
  "--sk-accent",
  "--sk-accent-fill",
  "--sk-aura-a",
  "--sk-aura-b",
  "--sk-bad",
  "--sk-bad-on",
  "--sk-bad-solid",
  "--sk-cast",
  "--sk-docked",
  "--sk-drawer-shadow",
  "--sk-family",
  "--sk-family-2",
  "--sk-float",
  "--sk-glow",
  "--sk-ground",
  "--sk-hilite",
  "--sk-human",
  "--sk-human-bg",
  "--sk-human-on",
  "--sk-info",
  "--sk-ink",
  "--sk-ink2",
  "--sk-ink3",
  "--sk-key-edge",
  "--sk-line",
  "--sk-line2",
  "--sk-logo-ring",
  "--sk-logo-tile",
  "--sk-ok",
  "--sk-on-accent",
  "--sk-rail-bad",
  "--sk-rail-bg",
  "--sk-rail-info",
  "--sk-rail-ink",
  "--sk-rail-ink2",
  "--sk-rail-line",
  "--sk-rail-ok",
  "--sk-rail-on",
  "--sk-rail-warn",
  "--sk-raised",
  "--sk-role-1",
  "--sk-role-2",
  "--sk-role-3",
  "--sk-role-4",
  "--sk-role-5",
  "--sk-role-6",
  "--sk-role-7",
  "--sk-role-director",
  "--sk-role-none",
  "--sk-scrim",
  "--sk-shadow",
  "--sk-sunk",
  "--sk-surface",
  "--sk-texture",
  "--sk-tint-blue",
  "--sk-tint-green",
  "--sk-tint-on",
  "--sk-tint-orange",
  "--sk-tint-pink",
  "--sk-tint-red",
  "--sk-tint-teal",
  "--sk-tint-violet",
  "--sk-tint-yellow",
  "--sk-warn",
];

/** What every style declares. */
const STYLE_TOKENS = [
  "--sk-backdrop",
  "--sk-density",
  "--sk-elevation",
  "--sk-font-display",
  "--sk-font-label",
  "--sk-font-mono",
  "--sk-font-ui",
  "--sk-glass",
  "--sk-key-depth",
  "--sk-label-tracking",
  "--sk-panel-radius",
  "--sk-radius",
  "--sk-round",
  "--sk-stroke",
  "--sk-title-case",
  "--sk-title-size",
  "--sk-title-tracking",
  "--sk-title-weight",
];

test("every palette is imported by the theme and declares the palette tokens; its dark mode redraws at least its colours", () => {
  const main = css("main.css");
  for (const { id } of PALETTES) {
    assert.ok(main.includes(`@import "./theme/palettes/${id}.css";`), `${id}: imported by main.css`);
    const palette = paletteModes(id);
    assert.deepEqual(Object.keys(palette.light).sort(), [...PALETTE_TOKENS].sort(), `${id}: its light mode`);
    for (const token of ['--sk-ground', '--sk-surface', '--sk-ink', '--sk-line', '--sk-accent', '--sk-docked']) assert.ok(token in palette.dark, `${id}: its dark mode redraws ${token}`);
    for (const token of Object.keys(palette.dark)) assert.ok(token in palette.light, `${id}: ${token}, in its dark mode only`);
  }
});

test("every style is imported by the theme and declares the style tokens, in one block that writes no colour", () => {
  const main = css("main.css");
  for (const { id } of STYLES) {
    assert.ok(main.includes(`@import "./theme/styles/${id}.css";`), `${id}: imported by main.css`);
    assert.deepEqual(Object.keys(styleTokens(id)).sort(), [...STYLE_TOKENS].sort(), `${id}: its tokens`);
    // What a style draws with, it takes from the palette's tokens (var(--sk-*), color-mix): never a colour of its own, whichever the mode.
    const written = css(`theme/styles/${id}.css`).replace(/\/\*[\s\S]*?\*\//g, "").replace(/url\([^)]*\)/g, "url()");
    assert.doesNotMatch(written, /#[0-9a-f]{3,8}\b/i, `${id}: no hex colour`);
    assert.doesNotMatch(written, /\b(rgba?|hsla?|hwb|lab|lch|oklab|oklch)\(/i, `${id}: no colour function`);
    assert.doesNotMatch(written, /\b(black|white|red|green|blue|yellow|orange|pink|purple|gray|grey|cyan|magenta|brown|navy|teal)\b/i, `${id}: no named colour`);
    assert.doesNotMatch(written, /\.dark/, `${id}: no mode of its own`);
  }
});

test("a palette declares no token of shape and a style none of colour: the two sets do not meet", () => {
  const shape = STYLE_TOKENS, colours = PALETTE_TOKENS;
  assert.deepEqual(shape.filter((t) => colours.includes(t)), []);
  for (const t of ["--sk-radius", "--sk-font-ui", "--sk-stroke", "--sk-backdrop", "--sk-elevation"]) assert.ok(shape.includes(t) && !colours.includes(t), t);
  for (const t of ["--sk-ground", "--sk-accent", "--sk-accent-fill", "--sk-float", "--sk-cast"]) assert.ok(colours.includes(t) && !shape.includes(t), t);
});

test("every palette gives a split's two colours, violet then teal, in both modes: the tints it already has, which each palette tunes to its grounds", () => {
  for (const { id } of PALETTES) {
    for (const [mode, tokens] of Object.entries(paletteModes(id).both)) {
      assert.equal(tokens["--sk-family"], tokens["--sk-tint-violet"], `${id} (${mode}): --sk-family is the violet`);
      assert.equal(tokens["--sk-family-2"], tokens["--sk-tint-teal"], `${id} (${mode}): --sk-family-2 is the teal`);
    }
  }
});

test("every palette's docked colour is opaque, in both modes: what is docked at a page's foot hides what scrolls under it", () => {
  for (const { id } of PALETTES) {
    for (const [mode, tokens] of Object.entries(paletteModes(id).both)) assert.equal(rgba(tokens["--sk-docked"] ?? "")[3], 1, `${id} (${mode}): --sk-docked has no alpha`);
  }
});

test("the verdict banner is opaque and in front of what sticks on a card's page, whatever the skin", () => {
  const card = css("components/card.css").replace(/\/\*[\s\S]*?\*\//g, "");
  const rule = (selector: string) => card.match(new RegExp(`^${selector.replace(/\./g, "\\.")}\\s*\\{([^}]*)\\}`, "m"))?.[1] ?? "";
  const z = (selector: string) => Number(/z-index:\s*(\d+)/.exec(rule(selector))?.[1]);
  assert.ok(z(".card-foot") > z(".card-course"), ".card-foot is in front of .card-course (the frieze that sticks)");
  assert.ok(z(".card-foot") > Number(/z-index:\s*(\d+)/.exec(css("components/page.css").match(/^\.page-dock\s*\{([^}]*)\}/m)?.[1] ?? "")?.[1]), ".card-foot is in front of .page-dock (the course)");
  assert.ok(z(".card-foot") > Number(/z-index:\s*(\d+)/.exec(css("components/page.css").match(/^\.page \.page-head\s*\{([^}]*)\}/m)?.[1] ?? "")?.[1]), ".card-foot is in front of the page's header");
  assert.ok(z(".card-foot") < 20, ".card-foot stays under the top bar");
  for (const selector of [".card-ask", ".card-refer"]) {
    const body = rule(selector);
    assert.match(body, /background-color:\s*var\(--sk-docked\)/, `${selector}: an opaque ground under its tint`);
    assert.doesNotMatch(body, /backdrop-filter|opacity/, `${selector}: no glass, no opacity`);
  }
});

/** What the console draws on what: its text, and its marks (a role's colour, what is drawn on a tint, a border). */
const TEXT = [
  ...["ink", "ink2", "ink3"].flatMap((ink) => ["ground", "surface", "raised"].map((on) => [ink, on])),
  ["ink", "docked"], ["ink2", "docked"], ["ink2", "sunk"], ["accent", "surface"], ["on-accent", "accent"], ["ok", "surface"], ["warn", "surface"], ["bad", "surface"], ["info", "surface"],
  ["rail-ink", "rail-bg"], ["rail-ink2", "rail-bg"], ["rail-warn", "rail-bg"],
];
const MARKS = [
  ...["director", "none", "1", "2", "3", "4", "5", "6", "7"].map((r) => [`role-${r}`, "surface"]),
  ...["red", "orange", "yellow", "green", "teal", "blue", "violet", "pink"].map((t) => ["tint-on", `tint-${t}`]),
];

/** Asserts that every pair reads at `least` at least, in both modes of the palette; what is drawn on the accent reads on each colour
 *  of its fill, a gradient's too. */
function assertReads(id: string, pairs: string[][], least: number) {
  for (const [mode, tokens] of Object.entries(paletteModes(id).both)) {
    const token = (name: string) => tokens[`--sk-${name}`] ?? "";
    const fill = token("accent-fill") === "var(--sk-accent)" ? [token("accent")] : token("accent-fill").match(/#[0-9a-f]{6}/gi) ?? [];
    assert.ok(fill.length, `${id} (${mode}): the accent's fill has a colour`);
    const drawn = [...pairs.map(([fg = "", bg = ""]) => [fg, token(fg), bg, token(bg)]), ...fill.map((c) => ["on-accent", token("on-accent"), "accent-fill", c])];
    for (const [fg, fgColour = "", bg, bgColour = ""] of drawn) {
      const ratio = contrast(fgColour, bgColour, token("ground"));
      assert.ok(ratio >= least, `${id} (${mode}): ${fg} on ${bg} (${bgColour}) is ${ratio.toFixed(2)}, under ${least}`);
    }
  }
}

test("every palette's text reads on what it is drawn on, in both modes (WCAG AA; 3:1 for a role's or a tint's colour)", () => {
  for (const { id } of PALETTES) {
    assertReads(id, TEXT, 4.5);
    assertReads(id, MARKS, 3);
  }
});

/** A colour's place in OKLab (Björn Ottosson's), where a distance is close to what the eye tells apart. */
function oklab(value: string): [number, number, number] {
  const [r = 0, g = 0, b = 0] = rgba(value).slice(0, 3).map((c) => c / 255).map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b), m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b), s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
}

/** The least OKLab distance two of a palette's role colours (the seven, and the Director's) may have: under it, two roles on a card read as one. */
const ROLE_APART = 0.08;

test("in every palette, in both modes, the seven role colours and the Director's are far enough from one another to be told apart", () => {
  const slots = ["director", "1", "2", "3", "4", "5", "6", "7"];
  for (const { id } of PALETTES) {
    for (const [mode, tokens] of Object.entries(paletteModes(id).both)) {
      const lab = slots.map((r) => [r, oklab(tokens[`--sk-role-${r}`] ?? "")] as const);
      for (const [i, [a, x]] of lab.entries()) {
        for (const [b, y] of lab.slice(i + 1)) {
          const d = Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]);
          assert.ok(d >= ROLE_APART, `${id} (${mode}): role-${a} and role-${b} are ${d.toFixed(3)} apart, under ${ROLE_APART}`);
        }
      }
    }
  }
});

/** The curtain's own palette, as theme/curtain.css writes it: the `--sk-curtain-*` custom properties of `.curtain` (light) or `html.dark .curtain` (dark). */
function curtainRoles(mode: string) {
  const rules = css("theme/curtain.css").replace(/\/\*[\s\S]*?\*\//g, "").split("}").map((r) => r.split("{") as [string, string | undefined]);
  const block = (name: string) => rules.find(([sel, b]) => b && sel.split(",").map((x) => x.trim().replace(/\s+/g, " ")).includes(name))?.[1] ?? "";
  const selector = mode === "dark" ? "html.dark .curtain" : ".curtain";
  const body = block(selector);
  assert.ok(body, `${selector}: the palette in theme/curtain.css`);
  const role = (name: string) => {
    const value = new RegExp(`--sk-curtain-${name}:\\s*(#[0-9a-f]{6})\\b`, "i").exec(body)?.[1] ?? "";
    assert.ok(value, `${selector}: --sk-curtain-${name} is a fixed colour`);
    return value;
  };
  return Object.fromEntries(["night", "haze", "ink", "shine", "moon", "accent", "star", "sea", "word", "status", "field", "alert"].map((n) => [n, role(n)]));
}

test("the curtain's palette is its own, the same over every palette: the mode alone changes it, and components/curtain.css writes no colour", () => {
  const written = css("components/curtain.css").replace(/\/\*[\s\S]*?\*\//g, "");
  assert.doesNotMatch(written, /#[0-9a-f]{3,8}\b|\b(rgba?|hsla?|oklch|oklab)\(/i);
  assert.doesNotMatch(written, /--sk-curtain-(night|haze|ink|shine|moon|accent|star|sea|word|status|field|alert):/);
  assert.match(css("main.css"), /@import "\.\/theme\/curtain\.css";/);
  assert.notDeepEqual(curtainRoles("light"), curtainRoles("dark"));
  assert.match(written, /\.curtain-failed \.curtain__retry \{[^}]*var\(--sk-curtain-word\)/);
  assert.match(written, /\.curtain__cartouche \{[^}]*box-shadow:[^;]*var\(--sk-curtain-night\)[^;]*var\(--sk-curtain-haze\)/);
  assert.doesNotMatch(written, /outline-offset/);
  assert.match(written, /@keyframes curtain-reflection \{ 0% \{ opacity: 0; \} 40% \{ opacity: 0\.35; \} 70% \{ opacity: 0\.7; \} \}/);
});

test("the curtain's roles read on its night, in both modes: moon, shine and accent at 3:1, the word and the status at 4.5:1", () => {
  for (const mode of ["light", "dark"]) {
    const r = curtainRoles(mode);
    for (const [name, least] of [["moon", 3], ["shine", 3], ["accent", 3], ["word", 4.5], ["status", 4.5]] as const) {
      const ratio = contrast(r[name]!, r.night!, r.night!);
      assert.ok(ratio >= least, `${mode}: ${name} on the night is ${ratio.toFixed(2)}, under ${least}`);
    }
  }
});

test("the palette Contraste is made for it: its text at 7:1 (WCAG AAA), its marks at 4.5:1, its borders at 3:1", () => {
  assert.ok(isPalette("contraste"));
  assertReads("contraste", TEXT, 7);
  assertReads("contraste", MARKS, 4.5);
  assertReads("contraste", [["line2", "surface"], ["line2", "ground"]], 3);
});

test("the default appearance is Orbite, both its palette and its style; only a known id is one", () => {
  assert.equal(DEFAULT_PALETTE, "orbite");
  assert.equal(DEFAULT_STYLE, "orbite");
  assert.equal(isPalette("partition"), true);
  assert.equal(isPalette("nope"), false);
  assert.equal(isStyle("contraste"), true);
  assert.equal(isStyle(undefined), false);
});

test("an unknown remembered value falls back to the default of its setting", () => {
  assert.equal(paletteOr("partition"), "partition");
  assert.equal(paletteOr("gone"), DEFAULT_PALETTE);
  assert.equal(paletteOr(null), DEFAULT_PALETTE);
  assert.equal(styleOr("estampe"), "estampe");
  assert.equal(styleOr("gone"), DEFAULT_STYLE);
  assert.equal(styleOr(undefined), DEFAULT_STYLE);
});

test("the skin remembered before the split is read as the palette and the style of its name; an unknown one is none", () => {
  assert.deepEqual(legacySkin("partition"), { palette: "partition", style: "partition" });
  assert.deepEqual(legacySkin("clavier"), { palette: "clavier", style: "clavier" });
  assert.equal(legacySkin("gone"), null);
  assert.equal(legacySkin(undefined), null);
});

test("what is remembered becomes the appearance: the new cookies, else the old skin (which is then migrated), else the defaults", () => {
  assert.deepEqual(appearanceFrom({}), { palette: "orbite", style: "orbite", migrated: false });
  assert.deepEqual(appearanceFrom({ skin: "partition" }), { palette: "partition", style: "partition", migrated: true });
  assert.deepEqual(appearanceFrom({ skin: "gone" }), { palette: "orbite", style: "orbite", migrated: false });
  assert.deepEqual(appearanceFrom({ palette: "strip", style: "contraste", skin: "partition" }), { palette: "strip", style: "contraste", migrated: false });   // the old skin is ignored
  assert.deepEqual(appearanceFrom({ style: "clavier", skin: "partition" }), { palette: "orbite", style: "clavier", migrated: false });   // one of the two is enough to ignore it
  assert.deepEqual(appearanceFrom({ palette: "gone", style: "gone" }), { palette: "orbite", style: "orbite", migrated: false });
});

test("the mode is the system's, light or dark; anything else is the system's", () => {
  assert.deepEqual(MODES.map((m) => m.id), ["system", "light", "dark"]);
  assert.equal(modeOr("dark"), "dark");
  assert.equal(modeOr("sepia"), "system");
  assert.equal(modeOr(undefined), "system");
});

// ---- the palettes a library offers (ADR 0093, D3): data, dressed by the console ----

const COLOURS = ["ground", "surface", "ink", "accent", "docked"];
const pulled = (word: string, extra: Partial<PulledPalette> = {}): PulledPalette => ({
  word, name: "", state: "pulled", problem: "",
  light: Object.fromEntries(COLOURS.map((k) => [k, "#336699"])),
  dark: Object.fromEntries(COLOURS.map((k) => [k, "rgb(1 2 3 / .5)"])),
  ...extra,
});

test("a pulled palette is chosen as library:<word>; one that vanished, was only offered, or no longer reads falls back to Orbite", () => {
  const here = [pulled("aurore"), pulled("offerte", { state: "to_pull" }), pulled("cassee", { problem: "le fichier manque" })];
  assert.equal(libraryId("aurore"), "library:aurore");
  assert.ok(isLibrary("library:aurore") && !isLibrary("library:") && !isLibrary("orbite"));
  assert.equal(paletteOr("library:aurore", here), "library:aurore");
  for (const gone of ["library:disparue", "library:offerte", "library:cassee"]) assert.equal(paletteOr(gone, here), DEFAULT_PALETTE, gone);
  assert.equal(paletteOr("library:aurore"), DEFAULT_PALETTE);   // nothing known of the library: the default
  assert.equal(paletteOr("partition", here), "partition");
  assert.equal(isPalette("library:aurore", here), true);
  assert.deepEqual(appearanceFrom({ palette: "library:aurore", style: "estampe" }, here), { palette: "library:aurore", style: "estampe", migrated: false });
  assert.equal(legacySkin("library:aurore"), null);
});

test("a palette of the console is dressed by its own file alone: its id on <html>, no variable", () => {
  assert.deepEqual(paletteHead("partition", []), { palette: "partition", style: "" });
});

test("a pulled palette is dressed on <html> by its tokens, light and dark, as variables of the head: the server's render has them from the first byte", () => {
  const head = paletteHead("library:aurore", [pulled("aurore")]);
  assert.equal(head.palette, "library:aurore");
  assert.match(head.style, /--sk-lib-ground:#336699;/);
  assert.match(head.style, /--sk-lib-dark-ground:rgb\(1 2 3 \/ \.5\);/);
  assert.equal(head.style.split(";").filter(Boolean).length, COLOURS.length * 2);
});

test("a palette that vanished leaves the head of the default one, and a value that is no colour is never written into it", () => {
  assert.deepEqual(paletteHead("library:disparue", [pulled("aurore")]), { palette: DEFAULT_PALETTE, style: "" });
  const bad = pulled("aurore", { light: { ground: "#fff; } body { display: none", surface: "url(x.png)", "x y": "#fff", ink: "#000" } });
  const head = paletteHead("library:aurore", [bad]);
  assert.doesNotMatch(head.style, /display|url|x y/);
  assert.match(head.style, /--sk-lib-ink:#000;/);
});

const libraryCss = () => {
  const text = css("theme/palettes/library.css");
  const blocks = Object.fromEntries([...text.matchAll(/^html(\.dark)?\[data-palette\^="library:"\]\s*\{([^}]*)\}/gm)].map(([, dark, body = ""]) => [dark ? "dark" : "light", declared(body)]));
  return { text, light: blocks.light ?? {}, dark: blocks.dark ?? {} };
};

test("library.css is imported, reads every colour of a palette from the variables of the head in both modes, and computes the rest from them", () => {
  assert.ok(css("main.css").includes('@import "./theme/palettes/library.css";'));
  const { light, dark } = libraryCss();
  const orbite = paletteModes("orbite");
  const derived = ["accent-fill", "glow", "float", "key-edge", "cast", "hilite", "texture", "aura-a", "aura-b"].map((t) => `--sk-${t}`);
  for (const token of Object.keys(orbite.light)) {
    assert.ok(token in light, `${token}: given in light mode`);
    const name = token.replace("--sk-", "");
    if (derived.includes(token)) {
      assert.match(light[token] ?? "", new RegExp(`var\\(--sk-lib-${name},`), `${token}: reads the palette's first, the composition after`);
      assert.match(dark[token] ?? "", new RegExp(`var\\(--sk-lib-dark-${name},`), `${token} (dark)`);
      assert.doesNotMatch(dark[token] ?? "", /--sk-lib-(?!dark-)/, `${token} (dark): never the light colour`);
    } else {
      assert.equal(light[token], `var(--sk-lib-${name})`, token);
      assert.equal(dark[token], `var(--sk-lib-dark-${name})`, `${token} (dark)`);
    }
  }
  assert.deepEqual(Object.keys(dark).sort(), Object.keys(light).sort(), "dark mode redraws the colours and the composed tokens");
});

test("the head of a palette carries the composed token it gives, and only in its mode", () => {
  const head = paletteHead("library:aurore", [pulled("aurore", { light: { ground: "#fff", cast: "#ff48b0" }, dark: { ground: "#000" } })]);
  assert.match(head.style, /--sk-lib-cast:#ff48b0;/);
  assert.doesNotMatch(head.style, /--sk-lib-dark-cast/);
});

test("what library.css composes writes no colour of its own: the palette's tokens, mixed", () => {
  const written = libraryCss().text.replace(/\/\*[\s\S]*?\*\//g, "");
  assert.doesNotMatch(written, /#[0-9a-f]{3,8}\b|\b(rgba?|hsla?)\(/i);
});

test("the curtain's field and alert read in both modes: the alert on the night and on the field, the word on the field, at 4.5:1", () => {
  for (const mode of ["light", "dark"]) {
    const r = curtainRoles(mode);
    for (const [fg, bg] of [["alert", "night"], ["alert", "field"], ["word", "field"]] as const) {
      const ratio = contrast(r[fg]!, r[bg]!, r[bg]!);
      assert.ok(ratio >= 4.5, `${mode}: ${fg} on the ${bg} is ${ratio.toFixed(2)}, under 4.5`);
    }
  }
  assert.equal(curtainRoles("light").field, "#faf6ec");
  assert.equal(curtainRoles("dark").alert, "#ffc96b");
});

// ---- the styles a library offers (ADR 0093, D12): typed values, which the console composes into the style's tokens ----

const pulledStyle = (word: string, values: Record<string, unknown> = {}, extra: Partial<PulledStyle> = {}): PulledStyle =>
  ({ word, name: "", state: "pulled", problem: "", base: "partition", values, ...extra }) as PulledStyle;

test("the pixel style of Lanterne 8 bits is composed from the grammar as it is: a hard shadow of 4 px, mono capital titles, square panels", () => {
  const lanterne = pulledStyle("lanterne", {
    radius: 0, "panel-radius": 0, "title-size": 24, "title-weight": 700, "title-case": "uppercase", "font-ui": "JetBrains Mono", "font-display": "JetBrains Mono",
    elevation: "hard", texture: "grid", "texture-size": 8, glass: false,
  }, { base: "estampe" });
  const head = styleHead("library:lanterne", [lanterne]);
  assert.equal(head.style, "estampe");   // the base brings the one-pixel stroke, the square pills, the mono labels
  for (const decl of ["--sk-elevation:4px 4px 0 0 var(--sk-cast);", "--sk-title-case:uppercase;", '--sk-font-display:"JetBrains Mono", ui-monospace, monospace;', "--sk-radius:0px;", "--sk-panel-radius:0px;", "--sk-glass:none;"]) assert.ok(head.vars.includes(decl), decl);
  assert.match(head.vars, /--sk-backdrop:[^;]*8px 8px[^;]*var\(--sk-ground\);/);
});

test("a pulled style is chosen as library:<word>; one that vanished, was only offered, no longer reads or has no base of the console falls back to Orbite", () => {
  const here = [pulledStyle("sobre"), pulledStyle("offert", {}, { state: "to_pull" }), pulledStyle("casse", {}, { problem: "le fichier manque" }), pulledStyle("autre", {}, { base: "autre" })];
  assert.equal(isStyle("library:sobre", here), true);
  assert.equal(styleOr("library:sobre", here), "library:sobre");
  for (const gone of ["library:disparu", "library:offert", "library:casse", "library:autre"]) assert.equal(styleOr(gone, here), DEFAULT_STYLE, gone);
  assert.equal(styleOr("library:sobre"), DEFAULT_STYLE);   // nothing known of the library: the default
  assert.deepEqual(appearanceFrom({ palette: "strip", style: "library:sobre" }, [], here), { palette: "strip", style: "library:sobre", migrated: false });
  assert.deepEqual(appearanceFrom({ palette: "strip", style: "library:disparu" }, [], here), { palette: "strip", style: DEFAULT_STYLE, migrated: false });
});

test("a style of the console is dressed by its own file alone: its id on <html>, no variable", () => {
  assert.deepEqual(styleHead("estampe", []), { style: "estampe", vars: "" });
  assert.deepEqual(styleHead("library:disparu", [pulledStyle("sobre")]), { style: DEFAULT_STYLE, vars: "" });
});

test("a pulled style puts its base on <html> and its values as the style's tokens: a radius of 4 is --sk-radius:4px, flat is no elevation", () => {
  const head = styleHead("library:sobre", [pulledStyle("sobre", { radius: 4, elevation: "flat" })]);
  assert.equal(head.style, "partition");
  assert.match(head.vars, /(^|;)--sk-radius:4px;/);
  assert.match(head.vars, /(^|;)--sk-elevation:none;/);
});

test("each value of a style becomes the token the console writes for it, from the palette's tokens and the families it knows", () => {
  const all = { "font-ui": "Rubik", "font-display": "Newsreader", "panel-radius": 20, "title-size": 30, "title-weight": 700, "title-case": "uppercase",
    density: 1.2, elevation: "lip", glass: true, texture: "aura-grid", "texture-size": 16 };
  const vars = Object.fromEntries(styleHead("library:sobre", [pulledStyle("sobre", all)]).vars.split(";").filter(Boolean).map((d) => [d.slice(0, d.indexOf(":")), d.slice(d.indexOf(":") + 1)]));
  assert.equal(vars["--sk-font-ui"], '"Rubik", system-ui, sans-serif');
  assert.equal(vars["--sk-font-display"], '"Newsreader", Georgia, serif');
  assert.equal(vars["--sk-panel-radius"], "20px");
  assert.equal(vars["--sk-title-size"], "30px");
  assert.equal(vars["--sk-title-weight"], "700");
  assert.equal(vars["--sk-title-case"], "uppercase");
  assert.equal(vars["--sk-density"], "1.2");
  assert.match(vars["--sk-elevation"] ?? "", /var\(--sk-cast\)/);
  assert.equal(vars["--sk-key-depth"], "4px");   // a lip is a key: it sinks when pressed
  assert.match(vars["--sk-glass"] ?? "", /^blur\(/);
  assert.match(vars["--sk-backdrop"] ?? "", /var\(--sk-aura-a\)[\s\S]*16px 16px[\s\S]*var\(--sk-ground\)$/);
  const more = { "title-tracking": -0.02, "label-tracking": 0.16, "font-label": "mono", stroke: 2, round: 6 };
  const grammar = Object.fromEntries(styleHead("library:sobre", [pulledStyle("sobre", more)]).vars.split(";").filter(Boolean).map((d) => [d.slice(0, d.indexOf(":")), d.slice(d.indexOf(":") + 1)]));
  assert.deepEqual(grammar, { "--sk-title-tracking": "-0.02em", "--sk-label-tracking": "0.16em", "--sk-font-label": "var(--sk-font-mono)", "--sk-stroke": "2px", "--sk-round": "6px" });
  assert.equal(styleHead("library:sobre", [pulledStyle("sobre", { "font-label": "ui" })]).vars, "--sk-font-label:var(--sk-font-ui);");
  assert.equal(styleHead("library:sobre", [pulledStyle("sobre", { elevation: "print" })]).vars, "--sk-elevation:3px 3px 0 0 var(--sk-cast);--sk-key-depth:0px;");
  assert.equal(styleHead("library:sobre", [pulledStyle("sobre", { texture: "dots", "texture-size": 18 })]).vars, "--sk-backdrop:radial-gradient(var(--sk-texture) 1.2px, transparent 1.6px) 0 0 / 18px 18px, var(--sk-ground);");
  const written = Object.values(vars).join(" ");   // the colours are the palette's: none written here
  assert.doesNotMatch(written, /#[0-9a-f]{3,8}\b|\b(rgba?|hsla?)\(/i);
  assert.equal(styleHead("library:sobre", [pulledStyle("sobre", { texture: "grain" })]).vars, "--sk-backdrop:var(--sk-grain), var(--sk-ground);");
});

test("a value the console does not know, of another type or out of its bounds, is ignored and never copied into the head", () => {
  const hostile = { radius: "4px;background:url(x)", "font-ui": 'x";}', texture: "url(x)", glass: "true", density: 3, "title-weight": 450, css: "body{}",
    "font-label": 'x";}', stroke: "2px;background:url(x)", round: 100, "label-tracking": -0.1, "title-tracking": 0.2, elevation: "3px" };
  for (const [key, value] of Object.entries({ ...hostile, radius: 999 })) {
    const head = styleHead("library:sobre", [pulledStyle("sobre", { [key]: value })]);
    assert.deepEqual(head, { style: "partition", vars: "" }, `${key} = ${JSON.stringify(value)}`);
  }
  const head = styleHead("library:sobre", [pulledStyle("sobre", { ...hostile, "title-size": 20 })]);
  assert.doesNotMatch(head.vars, /url|background|x";|body|999/);
  assert.equal(styleHead("library:sobre", [pulledStyle("sobre", { stroke: 4 })]).vars, "");
  assert.equal(head.vars, "--sk-title-size:20px;");
});

/** What debussy-templates will write for each style the core ships (card 313, TT): the values of its own file, over the base « orbite ». */
const TEMPLATES: Record<string, Record<string, unknown>> = {
  strip: { "font-ui": "Schibsted Grotesk", "font-display": "Schibsted Grotesk", radius: 3, "panel-radius": 3, density: 1, "title-weight": 600, "title-size": 26, "title-case": "none",
    "title-tracking": -0.01, "label-tracking": 0.1, "font-label": "mono", stroke: 1, round: 99, elevation: "flat", glass: false, texture: "none" },
  partition: { "font-ui": "Schibsted Grotesk", "font-display": "Newsreader", radius: 10, "panel-radius": 10, density: 1.2, "title-weight": 500, "title-size": 26, "title-case": "none",
    "title-tracking": -0.005, "label-tracking": 0.1, "font-label": "mono", stroke: 1, round: 99, elevation: "flat", glass: false, texture: "none" },
  estampe: { "font-ui": "Schibsted Grotesk", "font-display": "Big Shoulders", radius: 0, "panel-radius": 0, density: 1, "title-weight": 800, "title-size": 36, "title-case": "uppercase",
    "title-tracking": 0.01, "label-tracking": 0.16, "font-label": "mono", stroke: 1, round: 0, elevation: "print", glass: false, texture: "grain" },
  contraste: { "font-ui": "Archivo", "font-display": "Archivo", radius: 6, "panel-radius": 6, density: 1.1, "title-weight": 800, "title-size": 34, "title-case": "uppercase",
    "title-tracking": -0.02, "label-tracking": 0.06, "font-label": "ui", stroke: 2, round: 6, elevation: "hard", glass: false, texture: "dots", "texture-size": 18 },
  clavier: { "font-ui": "Rubik", "font-display": "Rubik", radius: 8, "panel-radius": 18, density: 1.1, "title-weight": 600, "title-size": 28, "title-case": "none",
    "title-tracking": -0.01, "label-tracking": 0.08, "font-label": "ui", stroke: 1, round: 6, elevation: "lip", glass: false, texture: "none" },
};

test("the grammar says every style the core ships: Orbite's tokens, over-written by a style's template values, are those of its own file", () => {
  /** Said alike: the first family of a stack, numbers read (.01em = 0.01em), `var(--sk-radius)` resolved. */
  const same = (tokens: Record<string, string>) => Object.fromEntries(Object.entries(tokens).map(([k, v]) => {
    const resolved = v.replace("var(--sk-radius)", tokens["--sk-radius"] ?? "");
    const first = k.startsWith("--sk-font-") && !v.startsWith("var(") ? (/^"([^"]+)"/.exec(v)?.[1] ?? v) : resolved;
    return [k, first.replace(/(^|[\s:(,])(-?)\.(\d)/g, "$1$20.$3").replace(/\s+/g, " ")];
  }));
  for (const [id, values] of Object.entries(TEMPLATES)) {
    const head = styleHead("library:t", [pulledStyle("t", values, { base: "orbite" })]);
    const written = Object.fromEntries(head.vars.split(";").filter(Boolean).map((d) => [d.slice(0, d.indexOf(":")), d.slice(d.indexOf(":") + 1)]));
    assert.deepEqual(same({ ...styleTokens("orbite"), ...written }), same(styleTokens(id)), id);
  }
});

test("the families a style may name are those the console declares (nuxt.config.ts), as the domain's FONTS", () => {
  const config = readFileSync(new URL("../../nuxt.config.ts", import.meta.url), "utf8");
  assert.deepEqual([...FONTS], [...config.matchAll(/\{ name: "([^"]+)", provider: "google"/g)].map(([, name]) => name));
});

test("the grain a style may lay is a token of the theme, the one estampe draws with", () => {
  assert.match(css("theme/base.css"), /:root\s*\{[^}]*--sk-grain:\s*url\("data:image\/svg\+xml/);
  assert.match(styleTokens("estampe")["--sk-backdrop"] ?? "", /^var\(--sk-grain\), var\(--sk-ground\)$/);
});

/** The colour OKLab says: the inverse of `oklab`, back in sRGB as `rgb(r g b)`. */
function fromOklab([L, a, b]: [number, number, number]): string {
  const [l, m, s] = [L + 0.3963377774 * a + 0.2158037573 * b, L - 0.1055613458 * a - 0.0638541728 * b, L - 0.0894841775 * a - 1.291485548 * b].map((x) => x ** 3) as [number, number, number];
  const linear = [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s, -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s];
  const [r, g, bl] = linear.map((c) => 255 * Math.min(1, Math.max(0, c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055)));
  return `rgb(${[r, g, bl].map((c) => (c as number).toFixed(3)).join(" ")})`;
}

/** `color-mix(in oklab, a p%, b)` of two opaque colours. */
function mix(a: string, percent: number, b: string): string {
  const [x, y] = [oklab(a), oklab(b)], p = percent / 100;
  return fromOklab([x[0] * p + y[0] * (1 - p), x[1] * p + y[1] * (1 - p), x[2] * p + y[2] * (1 - p)]);
}

/** A colour laid over the others, from the ground up, as the eye sees it. */
function flat(...layers: string[]): string {
  const [ground = "", ...on] = layers;
  const [r, g, b] = on.reduce((under, layer) => over(rgba(layer), under), rgba(ground));
  return `rgb(${[r, g, b].map((c) => (c as number).toFixed(3)).join(" ")})`;
}

/** What `[data-tok]` rules of components/base.css draw: kind -> [the tint the colour is taken from, its share of the mix with the ink]. */
function codeColours(): Record<string, [string, number]> {
  const rules = [...css("components/base.css").matchAll(/^\[data-tok="(\w+)"\]\s*\{([^}]*)\}/gm)];
  return Object.fromEntries(rules.map(([, kind = "", body = ""]) => {
    const [, from = "", share = ""] = /color:\s*color-mix\(in oklab,\s*var\(--sk-([\w-]+)\)\s+(\d+)%,\s*var\(--sk-ink\)\)/.exec(body) ?? [];
    assert.ok(from, `[data-tok=${kind}]: a colour mixed toward the ink`);
    return [kind, [from, Number(share)]];
  }));
}

test("every code token reads on every ground code is drawn on, in every palette and mode, and none is green or red", () => {
  const colours = codeColours();
  assert.deepEqual(Object.keys(colours).sort(), ["attr", "comment", "keyword", "name", "number", "string", "tag"]);
  for (const [kind, [from]] of Object.entries(colours)) assert.ok(!/^(ok|bad|tint-green|tint-red)$/.test(from), `${kind} is drawn from ${from}`);
  for (const { id } of PALETTES) {
    for (const [mode, tokens] of Object.entries(paletteModes(id).both)) {
      const v = (name: string) => tokens[`--sk-${name}`] ?? "";
      const tint = (c: string, a: number) => `rgb(${rgba(c).slice(0, 3).join(" ")} / ${a})`;
      const grounds: [string, string][] = [
        ["a block", flat(v("ground"), v("surface"), v("sunk"))],
        ["the context of a diff", flat(v("ground"), v("raised"))],
        ["an added line of a diff", flat(v("ground"), v("raised"), tint(v("ok"), 0.14))],
        ["a removed line of a diff", flat(v("ground"), v("raised"), tint(v("bad"), 0.14))],
        ["an added line of a source", flat(v("ground"), v("raised"), tint(v("ok"), 0.1))],
        ["a removed line of a source", flat(v("ground"), v("raised"), tint(v("bad"), 0.1))],
      ];
      for (const [on, ground] of grounds) {
        for (const [kind, [from, share]] of Object.entries(colours)) {
          const ratio = contrast(mix(v(from), share, v("ink")), ground, ground);
          assert.ok(ratio >= 4.5, `${id} (${mode}): ${kind} on ${on} is ${ratio.toFixed(2)}, under 4.5`);
        }
        if (/diff|source/.test(on) && /added|removed/.test(on)) assert.ok(contrast(v("ink"), ground, ground) >= 4.5, `${id} (${mode}): the ink on ${on}`);
      }
    }
  }
});

test("the Source view's code keeps its ligatures cut: the cell's font shorthand resets them, so the cell says them after it", () => {
  const rule = css("components/card-artifact.css").match(/^\.source__table--lines \.source__cell\s*\{([^}]*)\}/m)![1]!;
  assert.match(rule, /font:[^;]*;[^}]*font-variant-ligatures:\s*none/);
});
