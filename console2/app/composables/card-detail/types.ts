import type { Device, Lang, ThemeMode } from "~/data/types";

// Résultat d'une action sur le cœur : le message d'un refus est déjà en français, prêt à afficher.
export type ActionResult = { ok: true; note?: string } | { ok: false; message: string };
// Un retour sur une capture, en brouillon local avant l'envoi au cœur (un `proof-comment` par brouillon).
export type ProofDraft = { id: string; key: string; device: Device; lang: Lang; theme: ThemeMode; x?: number; y?: number; text: string };
export const DONE: Promise<ActionResult> = Promise.resolve({ ok: true });
