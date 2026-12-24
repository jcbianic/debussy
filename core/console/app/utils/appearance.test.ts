import { test } from "node:test";
import assert from "node:assert/strict";
import { globSync, readFileSync } from "node:fs";
import { latinFiles } from "../../modules/fonts/latin.mjs";
import { CURTAINS, curtainOr, headScript, DEFAULT_PALETTE, DEFAULT_STYLE, FONTS, MODES, PALETTES, STYLES, isLibrary, isPalette, isStyle, libraryId, fontLinks, modeOr, paletteHead, paletteOr, styleHead, styleOr, type PulledPalette, type PulledStyle } from "./appearance.ts";

const READ_FONT = "Source Serif 4";
const css = (path: string) => readFileSync(new URL(`../assets/css/${path}`, import.meta.url), "utf8");

const declared = (body: string) =>
  Object.fromEntries([...body.replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/(--sk-[a-z0-9-]+)\s*:\s*([^;]+);/g)].map(([, name = "", value = ""]) => [name, value.trim()]));

function paletteModes(id: string) {
  const own: Record<string, Record<string, string>> = {};
  for (const [, dark, of, body = ""] of css(`theme/palettes/${id}.css`).matchAll(/^html(\.dark)?\[data-palette="([^"]*)"\]\s*\{([^}]*)\}/gm)) {
    assert.equal(of, id, `${id}: its file dresses no other palette`);
    own[dark ? "dark" : "light"] = declared(body);
  }
  const light = own.light ?? {}, dark = own.dark ?? {};
  return { light, dark, both: { light, dark: { ...light, ...dark } } };
}

function styleTokens(id: string) {
  const file = css(`theme/styles/${id}.css`);
  const blocks = [...file.matchAll(/^html[^{]*\{([^}]*)\}/gm)];
  assert.equal(blocks.length, 1, `${id}: one block, for both modes`);
  assert.ok(file.includes(`html[data-style="${id}"] {`), `${id}: its file dresses its own style`);
  return declared(blocks[0]?.[1] ?? "");
}

type Rgba = [number, number, number, number];

function rgba(value: string): Rgba {
  const hex = /^#([0-9a-f]{6})$/i.exec(value)?.[1];
  if (hex) return [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16)).concat(1) as Rgba;
  const [, r = "", g = "", b = "", a = "1"] = /^rgba?\(\s*([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)(?:\s*[/,]\s*([\d.]+))?\s*\)$/.exec(value) ?? [];
  assert.ok(r, `not a colour: ${value}`);
  return [Number(r), Number(g), Number(b), Number(a)];
}

const over = ([r, g, b, a]: Rgba, [R, G, B]: Rgba): Rgba => [r * a + R * (1 - a), g * a + G * (1 - a), b * a + B * (1 - a), 1];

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
  assert.ok(PALETTES.length >= 2 && STYLES.length >= 1);
  for (const x of [...PALETTES, ...STYLES]) assert.ok(x.id && x.label && x.hint);
  assert.ok(isPalette(DEFAULT_PALETTE) && isStyle(DEFAULT_STYLE));
});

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
  "--sk-strike",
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

test("no style of the console blurs what lies behind its panels: a blur is drawn again on every frame the window changes, and a pulled style opts in", () => {
  for (const { id } of STYLES) assert.equal(styleTokens(id)["--sk-glass"], "none", `${id}: --sk-glass`);
});

test("the fixed ground is laid once, on html: on any other element it is painted again at every frame of a scroll", () => {
  const fixed = [...css("theme/base.css").matchAll(/([^{}]+)\{([^}]*)\}/g)].filter(([, , body]) => /background-attachment:\s*fixed|\bfixed\b[^;]*var\(--sk-backdrop\)/.test(body!)).map(([, selector]) => selector!.replace(/\/\*[^]*?\*\//g, "").trim());
  assert.deepEqual(fixed, ["html"]);
  assert.match(css("theme/base.css"), /\nbody \{[^}]*background: none/, "nor the ground Nuxt UI gives it");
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

test("the shell's top bar is opaque whatever the style: it lies on the docked colour and no style redraws it, so no card reads through it once scrolled", () => {
  const bar = /^\.topbar \{([^}]*)\}/m.exec(css("components/topbar.css"))![1]!;
  assert.match(bar, /background:\s*var\(--sk-docked\);/);
  for (const { id } of STYLES) assert.ok(!/--sk-docked|\.topbar/.test(css(`theme/styles/${id}.css`)), `${id} leaves the bar its ground`);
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

const TEXT = [
  ...["ink", "ink2", "ink3"].flatMap((ink) => ["ground", "surface", "raised"].map((on) => [ink, on])),
  ["ink", "docked"], ["ink2", "docked"], ["ink2", "sunk"], ["accent", "surface"], ["on-accent", "accent"], ["ok", "surface"], ["warn", "surface"], ["bad", "surface"], ["info", "surface"],
  ["rail-ink", "rail-bg"], ["rail-ink2", "rail-bg"], ["rail-warn", "rail-bg"],
  ["ink", "float"], ["ink2", "float"], ["ink3", "float"],
  ...["warn", "ok", "bad", "strike"].map((s) => ["tint-on", s]),
];
const MARKS = [
  ...["director", "none", "1", "2", "3", "4", "5", "6", "7"].map((r) => [`role-${r}`, "surface"]),
  ...["red", "orange", "yellow", "green", "teal", "blue", "violet", "pink"].map((t) => ["tint-on", `tint-${t}`]),
  ...["warn", "ok", "bad", "strike", "accent"].map((m) => [m, "float"]),
];

function assertReads(id: string, pairs: string[][], least: number) {
  for (const [mode, tokens] of Object.entries(paletteModes(id).both)) {
    const resolve = (value: string): string => {
      const via = /^var\((--[\w-]+)(?:,\s*(.+))?\)$/.exec(value.trim());
      return via ? resolve(tokens[via[1]!] ?? via[2] ?? "") : value;
    };
    const token = (name: string) => resolve(tokens[`--sk-${name}`] ?? "");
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

function oklab(value: string): [number, number, number] {
  const [r = 0, g = 0, b = 0] = rgba(value).slice(0, 3).map((c) => c / 255).map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b), m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b), s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
}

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
  assert.match(written, /@keyframes curtain-fade \{ 0% \{ opacity: 0; \} 40% \{ opacity: 0\.35; \} 70% \{ opacity: 0\.7; \} \}/);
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
  assert.equal(isPalette("contraste"), true);
  assert.equal(isPalette("nope"), false);
  assert.equal(isStyle("orbite"), true);
  assert.equal(isStyle(undefined), false);
});

test("an unknown remembered value falls back to the default of its setting", () => {
  assert.equal(paletteOr("contraste"), "contraste");
  assert.equal(paletteOr("gone"), DEFAULT_PALETTE);
  assert.equal(paletteOr(null), DEFAULT_PALETTE);
  for (const retired of ["strip", "partition", "estampe", "clavier"]) assert.equal(paletteOr(retired), DEFAULT_PALETTE, `palette ${retired}`);   // no longer shipped: a remembered choice opens on Orbite
  for (const retired of ["strip", "partition", "estampe", "contraste", "clavier"]) assert.equal(styleOr(retired), DEFAULT_STYLE, `style ${retired}`);
  assert.equal(styleOr("gone"), DEFAULT_STYLE);
  assert.equal(styleOr(undefined), DEFAULT_STYLE);
});

test("the mode is the system's, light or dark; anything else is the system's", () => {
  assert.deepEqual(MODES.map((m) => m.id), ["system", "light", "dark"]);
  assert.equal(modeOr("dark"), "dark");
  assert.equal(modeOr("sepia"), "system");
  assert.equal(modeOr(undefined), "system");
});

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
  assert.equal(paletteOr("library:aurore"), DEFAULT_PALETTE);
  assert.equal(paletteOr("contraste", here), "contraste");
  assert.equal(isPalette("library:aurore", here), true);
});

test("a palette of the console is dressed by its own file alone: its id on <html>, no variable", () => {
  assert.deepEqual(paletteHead("contraste", []), { palette: "contraste", style: "" });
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
  const derived = ["accent-fill", "glow", "float", "key-edge", "cast", "hilite", "texture", "aura-a", "aura-b", "strike"].map((t) => `--sk-${t}`);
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

const ORBITE = ["Space Grotesk", "Unbounded", "JetBrains Mono"];
const pulledStyle = (word: string, values: Record<string, unknown> = {}, extra: Partial<PulledStyle> = {}): PulledStyle =>
  ({ word, name: "", state: "pulled", problem: "", base: "orbite", values, ...extra }) as PulledStyle;

test("the pixel style of Lanterne 8 bits is composed from the grammar as it is: a hard shadow of 4 px, mono capital titles, square panels", () => {
  const lanterne = pulledStyle("lanterne", {
    radius: 0, "panel-radius": 0, "title-size": 24, "title-weight": 700, "title-case": "uppercase", "font-ui": "JetBrains Mono", "font-display": "JetBrains Mono",
    "title-tracking": 0.01, "label-tracking": 0.16, "font-label": "mono", stroke: 1, round: 0,
    elevation: "hard", texture: "grid", "texture-size": 8, glass: false,
  }, { base: "orbite" });
  const head = styleHead("library:lanterne", [lanterne]);
  assert.equal(head.style, "orbite");
  for (const decl of ["--sk-elevation:4px 4px 0 0 var(--sk-cast);", "--sk-title-case:uppercase;", '--sk-font-display:"JetBrains Mono", ui-monospace, monospace;', "--sk-radius:0px;", "--sk-panel-radius:0px;", "--sk-round:0px;", "--sk-stroke:1px;", "--sk-font-label:var(--sk-font-mono);", "--sk-glass:none;"]) assert.ok(head.vars.includes(decl), decl);
  assert.match(head.vars, /--sk-backdrop:[^;]*8px 8px[^;]*var\(--sk-ground\);/);
});

test("a pulled style is chosen as library:<word>; one that vanished, was only offered, no longer reads or has no base of the console falls back to Orbite", () => {
  const here = [pulledStyle("sobre"), pulledStyle("offert", {}, { state: "to_pull" }), pulledStyle("casse", {}, { problem: "le fichier manque" }), pulledStyle("autre", {}, { base: "autre" })];
  assert.equal(isStyle("library:sobre", here), true);
  assert.equal(styleOr("library:sobre", here), "library:sobre");
  for (const gone of ["library:disparu", "library:offert", "library:casse", "library:autre"]) assert.equal(styleOr(gone, here), DEFAULT_STYLE, gone);
  assert.equal(styleOr("library:sobre"), DEFAULT_STYLE);
});

test("a style of the console is dressed by its own file alone: its id on <html>, no variable", () => {
  assert.deepEqual(styleHead("orbite", []), { style: "orbite", vars: "", fonts: ORBITE });
  assert.deepEqual(styleHead("library:disparu", [pulledStyle("sobre")]), { style: DEFAULT_STYLE, vars: "", fonts: ORBITE });
});

test("a pulled style puts its base on <html> and its values as the style's tokens: a radius of 4 is --sk-radius:4px, flat is no elevation", () => {
  const head = styleHead("library:sobre", [pulledStyle("sobre", { radius: 4, elevation: "flat" })]);
  assert.equal(head.style, "orbite");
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
  assert.equal(vars["--sk-key-depth"], "4px");
  assert.match(vars["--sk-glass"] ?? "", /^blur\(/);
  assert.match(vars["--sk-backdrop"] ?? "", /var\(--sk-aura-a\)[\s\S]*16px 16px[\s\S]*var\(--sk-ground\)$/);
  const more = { "title-tracking": -0.02, "label-tracking": 0.16, "font-label": "mono", stroke: 2, round: 6 };
  const grammar = Object.fromEntries(styleHead("library:sobre", [pulledStyle("sobre", more)]).vars.split(";").filter(Boolean).map((d) => [d.slice(0, d.indexOf(":")), d.slice(d.indexOf(":") + 1)]));
  assert.deepEqual(grammar, { "--sk-title-tracking": "-0.02em", "--sk-label-tracking": "0.16em", "--sk-font-label": "var(--sk-font-mono)", "--sk-stroke": "2px", "--sk-round": "6px" });
  assert.equal(styleHead("library:sobre", [pulledStyle("sobre", { "font-label": "ui" })]).vars, "--sk-font-label:var(--sk-font-ui);");
  assert.equal(styleHead("library:sobre", [pulledStyle("sobre", { elevation: "print" })]).vars, "--sk-elevation:3px 3px 0 0 var(--sk-cast);--sk-key-depth:0px;");
  assert.equal(styleHead("library:sobre", [pulledStyle("sobre", { texture: "dots", "texture-size": 18 })]).vars, "--sk-backdrop:radial-gradient(var(--sk-texture) 1.2px, transparent 1.6px) 0 0 / 18px 18px, var(--sk-ground);");
  const written = Object.values(vars).join(" ");
  assert.doesNotMatch(written, /#[0-9a-f]{3,8}\b|\b(rgba?|hsla?)\(/i);
  assert.equal(styleHead("library:sobre", [pulledStyle("sobre", { texture: "grain" })]).vars, "--sk-backdrop:var(--sk-grain), var(--sk-ground);");
});

test("a value the console does not know, of another type or out of its bounds, is ignored and never copied into the head", () => {
  const hostile = { radius: "4px;background:url(x)", "font-ui": 'x";}', texture: "url(x)", glass: "true", density: 3, "title-weight": 450, css: "body{}",
    "font-label": 'x";}', stroke: "2px;background:url(x)", round: 100, "label-tracking": -0.1, "title-tracking": 0.2, elevation: "3px" };
  for (const [key, value] of Object.entries({ ...hostile, radius: 999 })) {
    const head = styleHead("library:sobre", [pulledStyle("sobre", { [key]: value })]);
    assert.deepEqual(head, { style: "orbite", vars: "", fonts: ORBITE }, `${key} = ${JSON.stringify(value)}`);
  }
  const head = styleHead("library:sobre", [pulledStyle("sobre", { ...hostile, "title-size": 20 })]);
  assert.doesNotMatch(head.vars, /url|background|x";|body|999/);
  assert.equal(styleHead("library:sobre", [pulledStyle("sobre", { stroke: 4 })]).vars, "");
  assert.equal(head.vars, "--sk-title-size:20px;");
});

test("the families a style may name are those the console declares (nuxt.config.ts), as the domain's FONTS", () => {
  const config = readFileSync(new URL("../../nuxt.config.ts", import.meta.url), "utf8");
  const declared = [...config.matchAll(/\{ name: "([^"]+)", provider: "google"/g)].map(([, name]) => name);
  assert.deepEqual([...FONTS], declared.filter((name) => name !== READ_FONT));
});

test("a style says the families its page is drawn with: those its file names, a pulled one's own in their place, each once", () => {
  const first = (stack = "") => stack.match(/^"([^"]+)"/)?.[1];
  for (const { id, fonts } of STYLES) assert.deepEqual([...fonts], ["ui", "display", "mono"].map((k) => first(styleTokens(id)[`--sk-font-${k}`])), id);
  const fonts = (values: Record<string, unknown>) => styleHead("library:sobre", [pulledStyle("sobre", values)]).fonts;
  assert.deepEqual(fonts({ radius: 4 }), ORBITE);
  assert.deepEqual(fonts({ "font-ui": "Rubik" }), ["Rubik", "Unbounded", "JetBrains Mono"]);
  assert.deepEqual(fonts({ "font-ui": "JetBrains Mono", "font-display": "JetBrains Mono" }), ["JetBrains Mono"]);
});

test("a page's head names the file of each family it is drawn with: the one of its Latin letters, upright, and nothing for a family the build does not know", () => {
  const face = (name: string, file: string, range: string, style = "normal") => `@font-face {\n  font-family: '${name}';\n  src: url("/_fonts/${file}.woff2") format(woff2);\n  font-display: swap;\n  unicode-range: ${range};\n  font-weight: 400;\n  font-style: ${style};\n}\n`;
  const latin = "U+0000-00FF,U+0131,U+0152-0153", more = "U+0100-02BA,U+02BD-02C5";
  const files = latinFiles(face("Rubik", "rubik-more", more) + face("Rubik", "rubik", latin) + face("Newsreader", "slanted", latin, "italic") + face("Newsreader", "news", latin) + face("Source Serif 4", "serif", latin));
  assert.deepEqual(files, { Rubik: "/_fonts/rubik.woff2", Newsreader: "/_fonts/news.woff2", "Source Serif 4": "/_fonts/serif.woff2" });
  assert.deepEqual(fontLinks(["Newsreader", "Archivo"], files), [{ rel: "preload", as: "font", type: "font/woff2", crossorigin: "", href: "/_fonts/news.woff2" }]);
  assert.deepEqual(latinFiles(""), {}, "`nuxt prepare` makes no sheet of the fonts");
});

test("the reading face is declared by the console, and named by a global token no style may set", () => {
  const config = readFileSync(new URL("../../nuxt.config.ts", import.meta.url), "utf8");
  const read = css("theme/base.css").match(/:root\s*\{[^}]*--sk-font-read:\s*"([^"]+)"/)?.[1];
  assert.equal(read, READ_FONT);
  assert.match(config, new RegExp(`\\{ name: "${READ_FONT}", provider: "google", global: true, weights: \\[400, 600\\], styles: \\["normal", "italic"\\] \\}`));
});

test("the grain a style may lay is a token of the theme", () => {
  assert.match(css("theme/base.css"), /:root\s*\{[^}]*--sk-grain:\s*url\("data:image\/svg\+xml/);
});

function fromOklab([L, a, b]: [number, number, number]): string {
  const [l, m, s] = [L + 0.3963377774 * a + 0.2158037573 * b, L - 0.1055613458 * a - 0.0638541728 * b, L - 0.0894841775 * a - 1.291485548 * b].map((x) => x ** 3) as [number, number, number];
  const linear = [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s, -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s];
  const [r, g, bl] = linear.map((c) => 255 * Math.min(1, Math.max(0, c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055)));
  return `rgb(${[r, g, bl].map((c) => (c as number).toFixed(3)).join(" ")})`;
}

function mix(a: string, percent: number, b: string): string {
  const [x, y] = [oklab(a), oklab(b)], p = percent / 100;
  return fromOklab([x[0] * p + y[0] * (1 - p), x[1] * p + y[1] * (1 - p), x[2] * p + y[2] * (1 - p)]);
}

function flat(...layers: string[]): string {
  const [ground = "", ...on] = layers;
  const [r, g, b] = on.reduce((under, layer) => over(rgba(layer), under), rgba(ground));
  return `rgb(${[r, g, b].map((c) => (c as number).toFixed(3)).join(" ")})`;
}

function codeColours(): Record<string, [string, number]> {
  const rules = [...css("components/base.css").matchAll(/^\[data-tok="(\w+)"\]\s*\{([^}]*)\}/gm)];
  return Object.fromEntries(rules.map(([, kind = "", body = ""]) => {
    const [, from = "", share = ""] = /color:\s*color-mix\(in oklab,\s*var\(--sk-([\w-]+)\)\s+(\d+)%,\s*var\(--sk-ink\)\)/.exec(body) ?? [];
    assert.ok(from, `[data-tok=${kind}]: a colour mixed toward the ink`);
    return [kind, [from, Number(share)]];
  }));
}

function diffGrounds(v: (name: string) => string): [string, string][] {
  const tint = (c: string, a: number) => `rgb(${rgba(c).slice(0, 3).join(" ")} / ${a})`;
  return [
    ["the context of a diff", flat(v("ground"), v("raised"))],
    ["an added line of a diff", flat(v("ground"), v("raised"), tint(v("ok"), 0.14))],
    ["a removed line of a diff", flat(v("ground"), v("raised"), tint(v("bad"), 0.14))],
  ];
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
        ...diffGrounds(v),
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

test("547:C3 the anchor is a frame with no tint and the selection a margin and a frame, and what is written on a selected row reads, in every palette and mode", () => {
  const sheet = css("components/card-artifact.css"), base = css("components/base.css");
  const rules = [...sheet.matchAll(/^\.diff--rows\s+([^{]*\[data-(?:anchor|range)[^{]*)\{([^}]*)\}/gm)];
  rules.splice(0, rules.length, ...rules.filter(([, selector = ""]) => !/data-noted/.test(selector)));
  assert.ok(rules.length >= 2, "the rules of the anchor and of the selection");
  for (const [, selector = "", body = ""] of rules) {
    const background = /(?:^|;|\s)background(?:-image)?:\s*([^;]*)/.exec(body)?.[1] ?? "";
    assert.ok(!/color-mix\(/.test(background), `${selector.trim()} lays a tint over its row: ${background}`);
  }
  const frame = (attr: string) => rules.find(([, sel = ""]) => sel.trim() === `[${attr}]`)?.[2] ?? "";
  const anchorFrame = /--sk-anchor-frame:[^;]*var\(--sk-([\w-]+)\)/.exec(frame("data-anchor"))?.[1] ?? "";
  const rangeFrame = /--sk-range-frame:[^;]*var\(--sk-([\w-]+)\)/.exec(frame("data-range"))?.[1] ?? "";
  assert.equal(anchorFrame, "ink3");
  assert.equal(rangeFrame, "accent");
  const numbers = /\[data-range\]\s+\.diff__n\s*\{[^}]*color:\s*var\(--sk-([\w-]+)\)/.exec(sheet)?.[1] ?? "";
  assert.equal(numbers, "on-accent");
  const sign = (kind: string) => {
    const [, from = "", share = ""] = new RegExp(`\\[data-kind="${kind}"\\]\\s+code::before\\s*\\{[^}]*color-mix\\(in oklab,\\s*var\\(--sk-(\\w+)\\)\\s+(\\d+)%,\\s*var\\(--sk-ink\\)\\)`).exec(base) ?? [];
    assert.ok(from, `the sign of a ${kind} line is mixed toward the ink`);
    return [from, Number(share)] as const;
  };
  assert.deepEqual(sign("add"), ["ok", 70]);
  assert.deepEqual(sign("del"), ["bad", 70]);
  const colours = codeColours();
  for (const { id } of PALETTES) {
    for (const [mode, tokens] of Object.entries(paletteModes(id).both)) {
      const v = (name: string) => tokens[`--sk-${name}`] ?? "";
      const need = id === "contraste" ? 7 : 4.5;
      const [context, added, removed] = diffGrounds(v);
      for (const [on, ground] of [context!, added!, removed!]) {
        const texts: [string, string][] = [["the ink", v("ink")], ...Object.entries(colours).map(([kind, [from, share]]) => [kind, mix(v(from), share, v("ink"))] as [string, string])];
        if (on === added![0]) texts.push(["the + sign", mix(v(sign("add")[0]), sign("add")[1], v("ink"))]);
        if (on === removed![0]) texts.push(["the − sign", mix(v(sign("del")[0]), sign("del")[1], v("ink"))]);
        for (const [what, colour] of texts) {
          const ratio = contrast(colour, ground, ground);
          assert.ok(ratio >= need, `${id} (${mode}): ${what} on ${on} is ${ratio.toFixed(2)}, under ${need}`);
        }
        for (const edge of [anchorFrame, rangeFrame]) assert.ok(contrast(v(edge), ground, ground) >= 3, `${id} (${mode}): the ${edge} frame on ${on}`);
      }
      assert.ok(contrast(v(numbers), v("accent"), v("accent")) >= need, `${id} (${mode}): the numbers on the accent`);
    }
  }
});

test("the Source view's code keeps its ligatures cut: the cell's font shorthand resets them, so the cell says them after it", () => {
  const rule = css("components/card-artifact.css").match(/^\.source__table--lines \.source__cell\s*\{([^}]*)\}/m)![1]!;
  assert.match(rule, /font:[^;]*;[^}]*font-variant-ligatures:\s*none/);
});

test("the waiting screen has three modes, Animated by default; a value that is none is Animated", () => {
  assert.deepEqual(CURTAINS.map((c) => c.id), ["animated", "still", "bare"]);
  assert.equal(curtainOr(undefined), "animated");
  assert.equal(curtainOr("still"), "still");
  assert.equal(curtainOr("bare"), "bare");
  for (const v of ["", "loud", null, undefined, 3]) assert.equal(curtainOr(v), "animated");
});

test("no curtain animation is declared outside html:not(still, bare), and bare hides the world and leaves the cartouche", () => {
  const written = css("components/curtain.css").replace(/\/\*[\s\S]*?\*\//g, "");
  const motion = /@media \(prefers-reduced-motion: no-preference\) \{([\s\S]*?)\n\}\n/.exec(written)![1]!;
  const rules = [...motion.matchAll(/^\s*([^{}@\n]+)\{[^}\n]*\banimation:[^}\n]*\}/gm)].map((m) => m[1]!.trim());
  assert.ok(rules.length >= 6);
  for (const r of rules) assert.match(r, /^html:not\(\[data-curtain="still"\], \[data-curtain="bare"\]\) \.curtain__layer--/, r);
  assert.match(written, /html\[data-curtain="bare"\] \.curtain__world \{[^}]*display: none/);
  assert.doesNotMatch(written, /data-curtain="bare"\][^{]*\.curtain__(cartouche|status|name|by|retry)/);
});

test("the cold-start script puts the cookie's mode on <html data-curtain>, Animated for anything else", () => {
  const run = (cookie: string) => {
    document.cookie.split(";").forEach((c) => { document.cookie = `${c.split("=")[0]!.trim()}=; max-age=0`; });
    if (cookie) document.cookie = cookie;
    delete document.documentElement.dataset.curtain;
    new Function(headScript())();
    return document.documentElement.dataset.curtain;
  };
  assert.equal(run("debussy-curtain=bare"), "bare");
  assert.equal(run("debussy-curtain=still"), "still");
  assert.equal(run("debussy-curtain=evil"), "animated");
  assert.equal(run(""), "animated");
  assert.equal(run("debussy-palette=contraste"), "animated");
  assert.equal(document.documentElement.dataset.palette, "contraste");
});

test("a pull request's state carries one accent: open is green, draft, merged and closed are muted, and none of it leaks onto Reka's triggers", () => {
  const strip = (file: string) => css(file).replace(/\/\*[\s\S]*?\*\//g, "");
  const board = strip("components/board.css");
  const base = strip("components/base.css");
  const card = strip("components/card.css");
  const body = (css: string, selector: string) => new RegExp(`^${selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\s*\\{([^}]*)\\}`, "m").exec(css)?.[1] ?? "";
  const WHERE = ":is(.pull-row__state, .pill, .pull-icon)";
  assert.doesNotMatch(board, /^\[data-state="(open|draft|merged|closed)"\]/m, "board.css: no bare state rule (Reka sets data-state on its triggers)");
  assert.match(body(board, `${WHERE}[data-state="open"]`), /color:\s*var\(--sk-ok\)/);
  for (const state of ["draft", "merged", "closed"]) assert.match(body(board, `${WHERE}[data-state="${state}"]`), /color:\s*var\(--sk-ink3\)/, state);
  assert.match(body(base, '.segmented__icon[data-state="open"]'), /--sk-ok/);
  for (const state of ["draft", "merged", "closed"]) assert.match(body(base, `.segmented__icon[data-state="${state}"]`), /color:\s*var\(--sk-ink3\)/, `segmented ${state}`);
  assert.doesNotMatch(`${board}${base}`, /data-state="(merged|closed|draft)"\][^{]*\{[^}]*--sk-(bad|violet|tint-violet|ink2)/, "no state keeps its own colour");
  assert.match(body(card, '.card-linkrow .pill[data-tone="neutral"]'), /color:\s*var\(--sk-ink3\)/, "the link's neutral pill is muted");
  assert.doesNotMatch(base, /^\.pill\[data-tone="neutral"\]/m, "the other neutral pills are left alone");
});

/** The custom properties the code sets on an element for the stylesheet to read, whose names it composes, so that no file writes them
 *  out: each says who sets it. A name the code writes out (`"--sk-fill": …`, `style="--sk-x:…"`, `setProperty("--sk-x", …)`) needs no entry. Only shrinks. */
const SET_BY_CODE: Record<string, string> = {
  "--sk-lib-": "a pulled palette's colours, which paletteHead puts on <html> (app/utils/appearance.ts)",
  "--sk-swatch-": "a palette's swatches, which LibraryPalettes binds to its sample (layers/instance)",
  "--sk-dag-": "a box's place in a card's DAG, which DagMap binds for each layout (layers/card)",
  "--sk-x": "a layer of the curtain's scene, which the domain writes into its SVG (debussy/instance/curtain.py)",
  "--sk-y": "the same", "--sk-w": "the same", "--sk-h": "the same", "--sk-period": "the same", "--sk-at": "the same",
};

test("every token the stylesheets read is declared, or set by the code that draws it; a theme's token is read with no fallback", () => {
  const root = new URL("../../", import.meta.url);
  const read = (path: string) => readFileSync(new URL(path, root), "utf8");
  const sheets = globSync("app/assets/css/**/*.css", { cwd: root }).map((path) => [path, read(path).replace(/\/\*[\s\S]*?\*\//g, "")] as const);
  const code = ["app", "layers"].flatMap((d) => globSync(`${d}/**/*.{vue,ts}`, { cwd: root })).filter((p) => !p.endsWith(".test.ts")).map(read).join("\n");
  const named = (text: string) => new Set([...text.matchAll(/(--sk-[a-z0-9-]+)\s*:/g)].map(([, n = ""]) => n));
  const declared = named(sheets.map(([, text]) => text).join("\n"));
  const theme = named(sheets.filter(([path]) => path.includes("/theme/")).map(([, text]) => text).join("\n"));
  const setByCode = (name: string) =>
    Object.keys(SET_BY_CODE).some((k) => (k.endsWith("-") ? name.startsWith(k) : name === k)) ||
    new RegExp(`["'\`]${name}["'\`]\\s*:|[;"'\`{\\s]${name}\\s*:|setProperty\\("${name}",`).test(code);
  const used = new Set<string>();
  for (const [path, text] of sheets) {
    for (const [, name = "", fallback] of text.matchAll(/var\((--sk-[a-z0-9-]+)\s*(,)?/g)) {
      used.add(name);
      assert.ok(declared.has(name) || setByCode(name), `${path}: var(${name}) reads a token nothing declares (a misspelt name draws nothing)`);
      if (path.includes("/components/")) assert.ok(!(fallback && theme.has(name)), `${path}: var(${name}, …) — a theme's token is always declared, its fallback only hides a misspelt name`);
    }
  }
  for (const k of Object.keys(SET_BY_CODE)) assert.ok([...used].some((n) => (k.endsWith("-") ? n.startsWith(k) : n === k)), `${k}: no stylesheet reads it any more, its entry goes`);
});

test("what floats over the page is opaque: no popover, menu or list laid over it has the raised ground, which some palettes let through (UX 38)", () => {
  const root = new URL("../../", import.meta.url);
  const given = globSync(["app/**/*.vue", "layers/*/app/**/*.vue"], { cwd: root }).flatMap((f) => [...readFileSync(new URL(f, root), "utf8").matchAll(/content: '([\w -]+)'/g)].flatMap((m) => m[1]!.split(" ")));
  assert.ok(given.includes("card-pulls__list"), "the classes handed to a popover's content are found");
  const rules = globSync("components/*.css", { cwd: new URL("../assets/css/", import.meta.url) }).flatMap((f) => [...css(f).replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ on: m[1]!.trim(), body: m[2]! })));
  const floats = ({ on, body }: { on: string; body: string }) => /position:\s*(absolute|fixed)/.test(body) && /__(list|hover|pop|menu)$/.test(on) || given.some((c) => new RegExp(`\\.${c}$`).test(on));
  assert.ok(rules.some((r) => floats(r) && r.on === ".runnav__list"));
  assert.deepEqual(rules.filter((r) => floats(r) && /background(-color)?:\s*var\(--sk-raised\)/.test(r.body)).map((r) => r.on), []);
});

test("UX 3: in the dark, the veil of a dialog is the palette's scrim, at least 60 % opaque", () => {
  assert.match(css("components/base.css"), /html\.dark \[data-slot="overlay"\] \{ background: var\(--sk-scrim\); \}/);
  for (const { id } of PALETTES) assert.ok(rgba(paletteModes(id).both.dark["--sk-scrim"]!)[3] >= 0.6, id);
});
