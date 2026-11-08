// Les skins que la console sait porter : le jeu de jetons de chacun est dans assets/css/theme/skins/<id>.css.
// Ajouter un skin = son fichier CSS, son @import dans main.css, son entrée ici.
export const SKINS = [
  { id: "strip", label: "Strip", hint: "bandes de progression, dense" },
  { id: "partition", label: "Partition", hint: "éditorial, calme" },
] as const;

export type SkinId = (typeof SKINS)[number]["id"];
export const DEFAULT_SKIN: SkinId = "strip";

export const isSkin = (v: unknown): v is SkinId => SKINS.some((s) => s.id === v);
/** Le skin demandé, ou celui par défaut quand la valeur mémorisée n'en est plus un. */
export const skinOr = (v: unknown): SkinId => (isSkin(v) ? v : DEFAULT_SKIN);
