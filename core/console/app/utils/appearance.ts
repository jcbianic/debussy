// The console's appearance is three independent choices. A palette is its colours, in both modes (assets/css/theme/palettes/<id>.css);
// a style is its shape, depth and texture (assets/css/theme/styles/<id>.css), drawn only with the palette's tokens; the mode (light, dark,
// the system's) is @nuxtjs/color-mode's. Adding a palette = its CSS file, its @import in main.css, its entry here; the same for a style.
// A palette defines `--sk-docked` in both modes, and it is opaque (no alpha, even where its panels are glass): what is docked at a page's
// foot (a card's decisions) hides what scrolls under it. appearance.test.ts holds it.
import type { Schemas } from "~/utils/gateway.gen";
import { tk } from "./i18n.ts";

export const PALETTES = [
  { id: "orbite", label: "Orbite", hint: tk("shell.appearance.palettes.orbite.hint") },
  { id: "contraste", label: "Contraste", hint: tk("shell.appearance.palettes.contraste.hint") },
] as const;

export const STYLES = [
  { id: "orbite", label: "Orbite", hint: tk("shell.appearance.styles.orbite.hint") },
] as const;

/** The palettes a library offers, pulled by the instance, are chosen as `library:<word>` (ADR 0093, D3): data only, dressed by theme/palettes/library.css. */
export type LibraryPaletteId = `library:${string}`;
/** The styles a library offers, pulled by the instance, are chosen as `library:<word>` too (ADR 0093, D12): a base of the console and typed values (styleHead). */
export type LibraryStyleId = `library:${string}`;
export type PaletteId = (typeof PALETTES)[number]["id"] | LibraryPaletteId;
type ConsoleStyleId = (typeof STYLES)[number]["id"];
export type StyleId = ConsoleStyleId | LibraryStyleId;
export const DEFAULT_PALETTE: PaletteId = "orbite";
export const DEFAULT_STYLE: ConsoleStyleId = "orbite";

/** What the console needs of a palette the instance holds (the gateway's `PaletteView`): its word, its state and its tokens by mode. */
export type PulledPalette = Pick<Schemas["PaletteView"], "word" | "name" | "state" | "problem" | "light" | "dark">;
/** What the console needs of a style the instance holds (the gateway's `StyleView`): its word, its state, its base and its values. */
export type PulledStyle = Pick<Schemas["StyleView"], "word" | "name" | "state" | "problem" | "base" | "values">;

const LIBRARY = "library:";
export const libraryId = (word: string): LibraryPaletteId => `${LIBRARY}${word}`;
export const isLibrary = (v: unknown): v is LibraryPaletteId => typeof v === "string" && v.startsWith(LIBRARY) && v.length > LIBRARY.length;
/** The palette or the style a `library:<word>` names, among those the instance pulled and whose file still reads. */
const pulledBy = <P extends { word: string; state: string; problem: string }>(v: unknown, pulled: readonly P[]) =>
  isLibrary(v) ? pulled.find((p) => p.word === v.slice(LIBRARY.length) && p.state === "pulled" && !p.problem) : undefined;
const isConsoleStyle = (v: unknown): v is ConsoleStyleId => STYLES.some((s) => s.id === v);
/** The style a `library:<word>` names, pulled, read, and on a base the console has. */
const styleBy = (v: unknown, pulled: readonly PulledStyle[]) => { const s = pulledBy(v, pulled); return s && isConsoleStyle(s.base) ? s : undefined; };

/** A palette of the console, or one the instance pulled (`pulled`: what the gateway said; none known, none is one). */
export const isPalette = (v: unknown, pulled: readonly PulledPalette[] = []): v is PaletteId => PALETTES.some((p) => p.id === v) || pulledBy(v, pulled) !== undefined;
/** A style of the console, or one the instance pulled whose base is one of them (`pulled`: what the gateway said). */
export const isStyle = (v: unknown, pulled: readonly PulledStyle[] = []): v is StyleId => isConsoleStyle(v) || styleBy(v, pulled) !== undefined;
/** The palette asked for, or the default one when the remembered value is no palette any more (a pulled palette that vanished included). */
export const paletteOr = (v: unknown, pulled: readonly PulledPalette[] = []): PaletteId => (isPalette(v, pulled) ? v : DEFAULT_PALETTE);
/** The style asked for, or the default one when the remembered value is no style any more (a pulled style that vanished or no longer reads included). */
export const styleOr = (v: unknown, pulled: readonly PulledStyle[] = []): StyleId => (isStyle(v, pulled) ? v : DEFAULT_STYLE);

/** A colour a pulled palette may carry into the head: the gateway checked it (hex, rgb(), hsl()); it is checked again here, so that no
 *  other text can reach a style attribute. */
const COLOUR = /^(#[0-9a-f]{3,8}|(rgba?|hsla?)\([0-9a-z .,%/+-]*\))$/i;

/** What `<html>` carries for a palette: `data-palette` and a `style` of variables. A pulled palette gives its tokens as `--sk-lib-<token>` (light) and
 *  `--sk-lib-dark-<token>` (dark), which theme/palettes/library.css reads; one that vanished is the default's, with no variable. Pure, so that the
 *  server's render and the browser's are one, and the first byte already has the colours. */
export function paletteHead(id: PaletteId, pulled: readonly PulledPalette[]): { palette: PaletteId; style: string } {
  const found = pulledBy(id, pulled);
  if (!found) return { palette: paletteOr(id, pulled), style: "" };
  const vars = ([["--sk-lib-", found.light], ["--sk-lib-dark-", found.dark]] as const).flatMap(([prefix, tokens]) =>
    Object.entries(tokens).filter(([k, v]) => /^[a-z0-9-]+$/.test(k) && COLOUR.test(v)).map(([k, v]) => `${prefix}${k}:${v};`));
  return { palette: id, style: vars.join("") };
}

/** The families a style may name, those the console declares (nuxt.config.ts; the domain's `FONTS`), each with the fallbacks of its kind. */
export const FONTS = ["Schibsted Grotesk", "JetBrains Mono", "Newsreader", "Space Grotesk", "Unbounded", "Big Shoulders", "Archivo", "Rubik"] as const;
const FALLBACK: Partial<Record<(typeof FONTS)[number], string>> = { "JetBrains Mono": "ui-monospace, monospace", Newsreader: "Georgia, serif" };
const family = (v: unknown) => FONTS.find((f) => f === v);
const stack = (v: unknown) => { const f = family(v); return f && `"${f}", ${FALLBACK[f] ?? "system-ui, sans-serif"}`; };

/** A whole number within its bounds (and its step), else nothing. */
const whole = (low: number, high: number, step = 1) => (v: unknown) => (typeof v === "number" && Number.isInteger(v) && v >= low && v <= high && (v - low) % step === 0 ? v : undefined);
const oneOf = <W extends string>(...words: W[]) => (v: unknown) => words.find((w) => w === v);
const px = (n?: number) => (n === undefined ? undefined : `${n}px`);
/** A number within its bounds, written in em, else nothing. */
const em = (low: number, high: number) => (v: unknown) => (typeof v === "number" && Number.isFinite(v) && v >= low && v <= high ? `${v}em` : undefined);

const ELEVATION = { flat: "none", soft: "inset 0 1px 0 var(--sk-hilite), 0 14px 36px -18px var(--sk-cast)", hard: "4px 4px 0 0 var(--sk-cast)", print: "3px 3px 0 0 var(--sk-cast)", lip: "0 6px 0 0 var(--sk-cast)" };
const GRID = (size: number) => `linear-gradient(var(--sk-texture) 1px, transparent 1px) 0 0 / ${size}px ${size}px, linear-gradient(90deg, var(--sk-texture) 1px, transparent 1px) 0 0 / ${size}px ${size}px`;
const AURA = "radial-gradient(60% 50% at 100% 0%, var(--sk-aura-a), transparent 70%), radial-gradient(50% 45% at 0% 100%, var(--sk-aura-b), transparent 70%)";
const DOTS = (size: number) => `radial-gradient(var(--sk-texture) 1.2px, transparent 1.6px) 0 0 / ${size}px ${size}px`;
const TEXTURE = { none: () => [], grid: (size: number) => [GRID(size)], dots: (size: number) => [DOTS(size)], grain: () => ["var(--sk-grain)"], aura: () => [AURA], "aura-grid": (size: number) => [AURA, GRID(size)] };

/** The tokens a pulled style's values give, each checked again against the bounds and the lists of the domain (instance/style.py): a value
 *  out of them is ignored, never copied. What is written is the console's: a family's stack, a length, a word, or an expression of the
 *  palette's tokens (the elevation, the glass, the texture); nothing of the file reaches the head as text. */
function styleVars(values: Readonly<Record<string, unknown>>): [string, string | undefined][] {
  const elevation = oneOf("flat", "soft", "hard", "print", "lip")(values.elevation);
  const texture = oneOf("none", "grid", "dots", "grain", "aura", "aura-grid")(values.texture);
  const font = oneOf("ui", "mono")(values["font-label"]);
  const density = typeof values.density === "number" && values.density >= 0.8 && values.density <= 1.4 ? String(values.density) : undefined;
  return [
    ["--sk-font-ui", stack(values["font-ui"])],
    ["--sk-font-display", stack(values["font-display"])],
    ["--sk-radius", px(whole(0, 24)(values.radius))],
    ["--sk-panel-radius", px(whole(0, 32)(values["panel-radius"]))],
    ["--sk-title-size", px(whole(14, 40)(values["title-size"]))],
    ["--sk-title-weight", whole(300, 800, 100)(values["title-weight"])?.toString()],
    ["--sk-title-case", oneOf("none", "uppercase")(values["title-case"])],
    ["--sk-title-tracking", em(-0.05, 0.1)(values["title-tracking"])],
    ["--sk-label-tracking", em(0, 0.3)(values["label-tracking"])],
    ["--sk-font-label", font && `var(--sk-font-${font})`],
    ["--sk-stroke", px(whole(1, 3)(values.stroke))],
    ["--sk-round", px(whole(0, 99)(values.round))],
    ["--sk-density", density],
    ["--sk-elevation", elevation && ELEVATION[elevation]],
    ["--sk-key-depth", elevation && (elevation === "lip" ? "4px" : "0px")],
    ["--sk-glass", typeof values.glass === "boolean" ? (values.glass ? "blur(18px) saturate(160%)" : "none") : undefined],
    ["--sk-backdrop", texture && [...TEXTURE[texture](whole(8, 64)(values["texture-size"]) ?? 28), "var(--sk-ground)"].join(", ")],
  ];
}

/** What `<html>` carries for a style: `data-style`, the base whose CSS applies, and the variables (`vars`) a pulled style's values give over
 *  it. A style of the console, or one that vanished (the default's), has none. Pure, so that the server's render and the browser's are one. */
export function styleHead(id: StyleId, pulled: readonly PulledStyle[]): { style: ConsoleStyleId; vars: string } {
  const found = styleBy(id, pulled);
  if (!found) return { style: isConsoleStyle(id) ? id : DEFAULT_STYLE, vars: "" };
  const vars = styleVars(found.values).filter(([, v]) => v !== undefined).map(([k, v]) => `${k}:${v};`).join("");
  return { style: found.base as ConsoleStyleId, vars };
}

// The mode, independent of both: each palette carries the tokens of both modes; « Auto » follows the system (@nuxtjs/color-mode). The
// console opens dark for whoever has chosen nothing (nuxt.config.ts), not by `modeOr`, which reads a remembered value only.
export const MODES = [
  { id: "system", label: tk("shell.appearance.modes.system.label"), hint: tk("shell.appearance.modes.system.hint") },
  { id: "light", label: tk("shell.appearance.modes.light.label") },
  { id: "dark", label: tk("shell.appearance.modes.dark.label") },
] as const;

export type ModeId = (typeof MODES)[number]["id"];
/** The mode asked for, or the system's when the value is no mode. */
export const modeOr = (v: unknown): ModeId => (MODES.some((m) => m.id === v) ? (v as ModeId) : "system");

// The waiting screen (the curtain), a fourth choice, independent of the others: animated, still, or bare (no scene, the cartouche only). It is CSS
// alone, carried by the cookie `debussy-curtain` and `<html data-curtain>` (components/curtain.css), so the cold start respects it too.
export const CURTAINS = [
  { id: "animated", label: tk("shell.appearance.curtains.animated") },
  { id: "still", label: tk("shell.appearance.curtains.still") },
  { id: "bare", label: tk("shell.appearance.curtains.bare") },
] as const;
export type CurtainId = (typeof CURTAINS)[number]["id"];
const DEFAULT_CURTAIN: CurtainId = "animated";
/** The waiting screen's mode asked for, or Animated when the value is none. */
export const curtainOr = (v: unknown): CurtainId => (CURTAINS.find((c) => c.id === v)?.id ?? DEFAULT_CURTAIN);

// The lake of the waiting screen: populated (its life: the heron, the boat and its lantern, the fireflies, the shooting star, the flashes of the stars) or empty
// (the scene without it), a fifth choice, CSS alone like the curtain's: the cookie `debussy-lake` and `<html data-lake>` (components/curtain.css).
export const LAKES = [{ id: "populated" }, { id: "empty" }] as const;
export type LakeId = (typeof LAKES)[number]["id"];
const DEFAULT_LAKE: LakeId = "populated";
/** The lake asked for, or the populated one when the value is none. */
export const lakeOr = (v: unknown): LakeId => (LAKES.find((l) => l.id === v)?.id ?? DEFAULT_LAKE);

/** The cold-start script, which has no Vue: it sets <html data-palette data-style data-curtain data-lake> from the cookies, each with its default. Serialised
 *  into the template (nuxt.config.ts), and run by the tests as the browser runs it. */
const cookieChoice = (name: string, ids: readonly { id: string }[], fallback: string) =>
  `var ${name}=(document.cookie.match(/(?:^|; )debussy-${name}=([^;]*)/)||[])[1];` +
  `d.dataset.${name}=${JSON.stringify(ids.map((i) => i.id))}.indexOf(${name})<0?${JSON.stringify(fallback)}:${name};`;
export const headScript = () =>
  `(function(){var d=document.documentElement;${cookieChoice("palette", PALETTES, DEFAULT_PALETTE)}${cookieChoice("style", STYLES, DEFAULT_STYLE)}${cookieChoice("curtain", CURTAINS, DEFAULT_CURTAIN)}${cookieChoice("lake", LAKES, DEFAULT_LAKE)}})()`;
