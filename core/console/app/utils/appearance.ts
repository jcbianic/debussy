// The console's appearance is three independent choices. A palette is its colours, in both modes (assets/css/theme/palettes/<id>.css);
// a style is its shape, depth and texture (assets/css/theme/styles/<id>.css), drawn only with the palette's tokens; the mode (light, dark,
// the system's) is @nuxtjs/color-mode's. Adding a palette = its CSS file, its @import in main.css, its entry here; the same for a style.
// A palette defines `--sk-docked` in both modes, and it is opaque (no alpha, even where its panels are glass): what is docked at a page's
// foot (a card's decisions) hides what scrolls under it. appearance.test.ts holds it.
export const PALETTES = [
  { id: "strip", label: "Strip", hint: "vert-de-gris sobre, vif la nuit" },
  { id: "partition", label: "Partition", hint: "violet doux sur gris bleuté" },
  { id: "orbite", label: "Orbite", hint: "cyan, violet et rose sur nuit profonde" },
  { id: "estampe", label: "Estampe", hint: "papier crème, encre bleue, rose fluo" },
  { id: "contraste", label: "Contraste", hint: "noir, blanc et jaune, contraste fort (AAA)" },
  { id: "clavier", label: "Clavier", hint: "couleurs franches : crème, anthracite, une touche orange" },
] as const;

export const STYLES = [
  { id: "strip", label: "Strip", hint: "bandes de progression, dense" },
  { id: "partition", label: "Partition", hint: "éditorial, calme" },
  { id: "orbite", label: "Orbite", hint: "futuriste : verre, lueurs, grille" },
  { id: "estampe", label: "Estampe", hint: "affiche sérigraphiée : angles droits, grain, ombre décalée" },
  { id: "contraste", label: "Contraste", hint: "néo-brutaliste : traits épais, ombre dure, pois" },
  { id: "clavier", label: "Clavier", hint: "des touches pour boutons, des sous-verres épais pour cartes" },
] as const;

export type PaletteId = (typeof PALETTES)[number]["id"];
export type StyleId = (typeof STYLES)[number]["id"];
export const DEFAULT_PALETTE: PaletteId = "orbite";
export const DEFAULT_STYLE: StyleId = "orbite";

export const isPalette = (v: unknown): v is PaletteId => PALETTES.some((p) => p.id === v);
export const isStyle = (v: unknown): v is StyleId => STYLES.some((s) => s.id === v);
/** The palette asked for, or the default one when the remembered value is no palette any more. */
export const paletteOr = (v: unknown): PaletteId => (isPalette(v) ? v : DEFAULT_PALETTE);
/** The style asked for, or the default one when the remembered value is no style any more. */
export const styleOr = (v: unknown): StyleId => (isStyle(v) ? v : DEFAULT_STYLE);

/** What a skin, which the console remembered as one choice before the split, is: the palette and the style of its name (none if unknown). */
export const legacySkin = (v: unknown): { palette: PaletteId; style: StyleId } | null => (isPalette(v) && isStyle(v) ? { palette: v, style: v } : null);

/** The appearance the cookies stand for: the palette and the style remembered, else the old skin's pair (`migrated`: to be written as
 *  the new cookies), else the defaults. The old skin is read only while neither new cookie exists, so that it never overrides a choice. */
export function appearanceFrom(cookies: { skin?: unknown; palette?: unknown; style?: unknown }) {
  const chosen = cookies.palette != null || cookies.style != null;
  const legacy = chosen ? null : legacySkin(cookies.skin);
  return legacy
    ? { ...legacy, migrated: true }
    : { palette: paletteOr(cookies.palette), style: styleOr(cookies.style), migrated: false };
}

// The mode, independent of both: each palette carries the tokens of both modes; « Auto » follows the system (@nuxtjs/color-mode). The
// console opens dark for whoever has chosen nothing (nuxt.config.ts), not by `modeOr`, which reads a remembered value only.
export const MODES = [
  { id: "system", label: "Auto", hint: "celui du système" },
  { id: "light", label: "Clair" },
  { id: "dark", label: "Sombre" },
] as const;

export type ModeId = (typeof MODES)[number]["id"];
/** The mode asked for, or the system's when the value is no mode. */
export const modeOr = (v: unknown): ModeId => (MODES.some((m) => m.id === v) ? (v as ModeId) : "system");
