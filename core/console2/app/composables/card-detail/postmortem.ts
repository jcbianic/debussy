// Le post-mortem d'une carte livrée (ADR 0007) : validé ici (obligatoire, bornes), puis une commande `postmortem` ; le détail est relu au cœur.
// Le dernier enregistrement fait foi : renvoyer le formulaire remplace l'écrit précédent. Cœur seulement ; `can` est faux en démo.
import { buildPostmortem, type PostmortemDraft } from "~/utils/postmortem";
import type { CardAct } from "./act";
import type { CardCtx } from "./context";
import type { ActionResult } from "./types";

export function usePostmortem(ctx: CardCtx, a: CardAct) {
  const { id, gw, demo } = ctx;
  function recordPostmortem(draft: PostmortemDraft): Promise<ActionResult> {
    const built = buildPostmortem(id.value, draft);
    if (!built.ok) return Promise.resolve({ ok: false, message: built.message });
    return a.act("postmortem", built.command);
  }
  const can = computed(() => ({ postmortem: !demo.value && gw.can("postmortem") }));
  return { recordPostmortem, can };
}
