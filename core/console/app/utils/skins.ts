// The skins the console can wear: each one's set of tokens is in assets/css/theme/skins/<id>.css: its colours, its fonts, and its
// shape, depth and texture (borders, shadows, glass, backdrop). Adding a skin = its CSS file, its @import in main.css, its entry here.
// A skin defines `--sk-docked` in both modes, and it is opaque (no alpha, even where its panels are glass): what is docked at a page's foot
// (a card's decisions) hides what scrolls under it. skins.test.ts holds it.
export const SKINS = [
  { id: "strip", label: "Strip", hint: "bandes de progression, dense" },
  { id: "partition", label: "Partition", hint: "éditorial, calme" },
  { id: "orbite", label: "Orbite", hint: "futuriste : verre, lueurs, grille" },
  { id: "estampe", label: "Estampe", hint: "affiche sérigraphiée : papier grainé, encre bleue, rose fluo" },
  { id: "contraste", label: "Contraste", hint: "néo-brutaliste, contraste fort (AAA) : écran projeté, pièce lumineuse" },
  { id: "clavier", label: "Clavier", hint: "couleurs franches : des touches pour boutons, des sous-verres épais pour cartes" },
] as const;

export type SkinId = (typeof SKINS)[number]["id"];
export const DEFAULT_SKIN: SkinId = "strip";

export const isSkin = (v: unknown): v is SkinId => SKINS.some((s) => s.id === v);
/** The skin asked for, or the default one when the remembered value is no skin any more. */
export const skinOr = (v: unknown): SkinId => (isSkin(v) ? v : DEFAULT_SKIN);

// The mode, independent of the skin: each skin carries the tokens of both modes; « Auto » follows the system
// (@nuxtjs/color-mode).
export const MODES = [
  { id: "system", label: "Auto", hint: "celui du système" },
  { id: "light", label: "Clair" },
  { id: "dark", label: "Sombre" },
] as const;

export type ModeId = (typeof MODES)[number]["id"];
/** The mode asked for, or the system's when the value is no mode. */
export const modeOr = (v: unknown): ModeId => (MODES.some((m) => m.id === v) ? (v as ModeId) : "system");
