// Copié de debussy@791c1b0 (src/gateway/contract/proof.ts), ne pas éditer ici.
// ─── Preuves visuelles (ADR 0006) : captures produites par une commande de l'instance ─────────────
export const PROOF_DEVICES = ["mobile", "desktop"] as const;
export const PROOF_LANGS = ["fr", "en"] as const;
export const PROOF_THEMES = ["light", "dark"] as const;

// `beforeUrl` est absent pour un écran nouveau. Les URL se lisent par `GET /api/card/:task/artifact/<chemin>`.
export type ProofVariantView = { device: (typeof PROOF_DEVICES)[number]; lang: (typeof PROOF_LANGS)[number]; theme: (typeof PROOF_THEMES)[number]; beforeUrl?: string; afterUrl: string };
// Un retour sur une capture ; `x` et `y` en pourcentage de l'image (0..100), ensemble ou pas du tout.
export type ProofCommentView = {
  id: string;
  device: ProofVariantView["device"];
  lang: ProofVariantView["lang"];
  theme: ProofVariantView["theme"];
  x?: number;
  y?: number;
  text: string;
  at: string;
  status: "sent" | "considered";
  consumedIteration?: number;
};
export type ProofKeyView = {
  id: string;
  name: string;
  // Ce qu'il faut vérifier sur cet écran.
  expected: string;
  // Le commit qui a produit la capture (la dernière de cette clé).
  commit: string;
  capturedAt: string;
  // `commit !== head` ; absent quand `head` est inconnu (jamais deviné).
  stale?: boolean;
  devices: ProofVariantView["device"][];
  langs: ProofVariantView["lang"][];
  themes: ProofVariantView["theme"][];
  variants: ProofVariantView[];
  // Valable pour cette capture : une régénération le remet à zéro.
  review?: { state: "ok" | "retry"; at: string; note?: string };
  comments: ProofCommentView[];
};
export type VisualView = { head?: string; keys: ProofKeyView[] };
