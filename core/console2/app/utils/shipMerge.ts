// La fusion d'une release dans main depuis la Livraison (commande `ship-merge`, = /api/ship/merge de la v1). Pur, testable sans Nuxt.
import type { Receipt } from "@contract";
import type { ReleaseDetailView } from "../../contract-guildery/releases.ts";

export type ShipMergeState = "merged" | "unsupported" | "waiting" | "ready";

// « ready » seulement si la passerelle sert la commande, que la Livraison est verte et que la tête vue est connue : sans elle la v1 refuserait (`--match-head-commit`).
export function shipMergeState(detail: ReleaseDetailView | undefined, merged: boolean, served: boolean): ShipMergeState {
  if (merged) return "merged";
  if (!served) return "unsupported";
  return detail?.ship?.ready && detail.ship.head ? "ready" : "waiting";
}

export const shipMergeCommand = (id: string, head: string) => ({ kind: "ship-merge" as const, id, head });

type Post = (command: ReturnType<typeof shipMergeCommand>) => Promise<unknown>;

// Le reçu de la passerelle, ou un reçu « unavailable » quand elle ne répond pas (le bouton n'est jamais bloqué par une exception).
export async function sendShipMerge(post: Post, id: string, head: string): Promise<Receipt> {
  try {
    const r = (await post(shipMergeCommand(id, head))) as Receipt | undefined;
    if (r && typeof r === "object" && "ok" in r) return r;
    return { ok: false, error: { code: "unavailable", message: "réponse inattendue du cœur" } };
  } catch (e) {
    return { ok: false, error: { code: "unavailable", message: (e as Error).message } };
  }
}
