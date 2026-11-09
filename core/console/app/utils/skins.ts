// The skins the console can wear: each one's set of tokens is in assets/css/theme/skins/<id>.css. Adding a
// skin = its CSS file, its @import in main.css, its entry here.
export const SKINS = [
  { id: "strip", label: "Strip", hint: "bandes de progression, dense" },
  { id: "partition", label: "Partition", hint: "éditorial, calme" },
  { id: "nocturne", label: "Nocturne", hint: "chaud, tamisé, sombre d'abord" },
  { id: "estampe", label: "Estampe", hint: "encre sur papier, net" },
  { id: "contraste", label: "Contraste", hint: "contraste fort (AAA), pour un écran projeté ou une pièce lumineuse" },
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
