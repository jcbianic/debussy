// L'onglet Écrans d'un vrai cœur (components/card/ProofImages.vue) : ce qui se lit d'un écran clé et de la configuration choisie (appareil, langue, thème),
// sans Vue ni passerelle. Les règles de sélection (variantAt, select, axisAvailable) sont celles d'utils/cardView.
import type { Device, Lang, ProofKeyDisplay, ThemeMode } from "../data/types.ts";
import type { ProofSelection } from "./cardView.ts";
import { fmtDuration } from "./format.ts";

const LBL = { mobile: "Mobile", desktop: "Bureau", fr: "FR", en: "EN", light: "Clair", dark: "Sombre" } as const;
export const PROOF_LABELS = LBL;
export const PROOF_ICONS: Record<string, string> = { mobile: "i-lucide-smartphone", desktop: "i-lucide-monitor", light: "i-lucide-sun", dark: "i-lucide-moon" };

type Config = { device: Device; lang: Lang; theme: ThemeMode };
export const proofCfgLabel = (c: Config): string => `${LBL[c.device]} · ${LBL[c.lang]} · ${LBL[c.theme]}`;
export const proofRatio = (d: Device): number => (d === "mobile" ? 390 / 844 : 1280 / 800);
export const proofAlt = (key: ProofKeyDisplay | undefined, side: "Avant" | "Après", c: Config | undefined): string => (key && c ? `${side} : ${key.name}, ${proofCfgLabel(c)}` : side);

// Les captures de l'écran clé, toutes configurations, avant puis après : ← / → les parcourent dans la visionneuse (ProofImage).
export const proofGallery = (key: ProofKeyDisplay | undefined): { src: string; alt: string }[] =>
  (key?.variants ?? []).flatMap((v) => [
    ...(v.beforeUrl ? [{ src: v.beforeUrl, alt: proofAlt(key, "Avant", v) }] : []),
    { src: v.afterUrl, alt: proofAlt(key, "Après", v) },
  ]);

// Les trois axes de choix, avec ce que l'écran clé offre sur chacun.
export const proofAxes = (key: ProofKeyDisplay | undefined) =>
  key ? ([["device", "Appareil", key.devices], ["lang", "Langue", key.langs], ["theme", "Thème de l'écran", key.themes]] as const) : [];

export type ProofDraftLike = { id: string; key: string; text: string; device: Device; lang: Lang; theme: ThemeMode; x?: number; y?: number };
export type ProofRow = { id: string; text: string; cfg: string; x?: number; y?: number; n: number; here: boolean; status: string; tone: "draft" | "sent" | "considered"; draft: boolean };

// Les retours sur cet écran : ceux du cœur, puis les brouillons locaux. Les repères (ceux qui ont une position, dans la configuration choisie) sont numérotés dans cet ordre.
export function proofRows(key: ProofKeyDisplay | undefined, sel: ProofSelection, drafts: ProofDraftLike[]): ProofRow[] {
  if (!key) return [];
  const same = (c: Config) => c.device === sel.device && c.lang === sel.lang && c.theme === sel.theme;
  let n = 0;
  const make = (c: { id: string; text: string; x?: number; y?: number } & Config, status: string, tone: ProofRow["tone"], draft: boolean): ProofRow => {
    const here = same(c);
    const pos = c.x !== undefined && c.y !== undefined;
    return { id: c.id, text: c.text, cfg: proofCfgLabel(c), ...(pos ? { x: c.x, y: c.y } : {}), n: here && pos ? ++n : 0, here, status, tone, draft };
  };
  const sent = key.comments.map((c) => make(c, c.status === "considered" ? (c.consumedIteration === undefined ? "pris en compte" : `pris en compte à l'itération ${c.consumedIteration}`) : "envoyé", c.status, false));
  return [...sent, ...drafts.filter((d) => d.key === key.id).map((d) => make(d, "brouillon, pas encore envoyé", "draft", true))];
}

export const proofAge = (min?: number): string => (min === undefined ? "" : ` · ${min < 1 ? "à l'instant" : `il y a ${fmtDuration(min)}`}`);

export function proofReviewText(key: ProofKeyDisplay | undefined): string {
  const r = key?.review;
  if (!r) return "";
  const when = r.atMin === undefined ? "" : r.atMin < 1 ? " à l'instant" : ` il y a ${fmtDuration(r.atMin)}`;
  return `${r.state === "ok" ? "Validé" : "À revoir"}${when}`;
}

export const proofsSentNote = (n: number): string => `${n} retour${n > 1 ? "s" : ""} renvoyé${n > 1 ? "s" : ""} à la session`;
export const proofsFailedNote = (n: number): string => `${n} retour${n > 1 ? "s" : ""} non envoyé${n > 1 ? "s" : ""}`;
