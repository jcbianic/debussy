// Le verdict du Directeur sur une PR, en direct (commande `pr-verdict`, = /api/pr de la v1). Pur, testable sans Nuxt.
// « Changements » et « Question » veulent une note (refus de la v1 sinon) ; « Preuve… » (une ligne du catalogue) n'est pas proposée d'ici.
import type { Receipt } from "@contract";
import type { PullVerdictKind, ReleaseCommand } from "../../contract-guildery/releases";

export const PR_VERDICT_CHOICES = ["approve", "changes", "question", "hold"] as const satisfies readonly PullVerdictKind[];
export type PrVerdictChoice = (typeof PR_VERDICT_CHOICES)[number];
export const NOTE_REQUIRED: readonly PrVerdictChoice[] = ["changes", "question"];
export const PR_NOTE_MAX = 3000;

export type PrVerdictCommand = Extract<ReleaseCommand, { kind: "pr-verdict" }>;

// Le choix et la note -> la commande, ou le champ à corriger.
export function prVerdictCommand(id: string, pr: number, verdict: PrVerdictChoice | null, note: string): { command: PrVerdictCommand } | { field: "verdict" | "note" } {
  if (!verdict) return { field: "verdict" };
  const n = note.trim();
  if ((NOTE_REQUIRED.includes(verdict) && !n) || n.length > PR_NOTE_MAX) return { field: "note" };
  return { command: { kind: "pr-verdict", id, pr, verdict, ...n ? { note: n } : {} } };
}

type Post = (command: PrVerdictCommand) => Promise<unknown>;

// Le reçu de la passerelle, ou un reçu « unavailable » quand elle ne répond pas (le bouton n'est jamais bloqué par une exception).
export async function sendPrVerdict(post: Post, command: PrVerdictCommand): Promise<Receipt> {
  try {
    const r = (await post(command)) as Receipt | undefined;
    if (r && typeof r === "object" && "ok" in r) return r;
    return { ok: false, error: { code: "unavailable", message: "réponse inattendue du cœur" } };
  } catch (e) {
    return { ok: false, error: { code: "unavailable", message: (e as Error).message } };
  }
}
