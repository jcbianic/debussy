// Le dialogue d'une carte avec son orchestrateur : un message libre, et « où en est-on ? ». Cœur seulement (la démo a sa conversation simulée dans l'onglet
// Orchestration) ; `can` est faux chez elle. `message` est propre à la carte : l'orchestrateur d'une carte orchestrée seulement.
import type { CardAct } from "./act";
import type { CardCtx } from "./context";
import type { ActionResult } from "./types";

export function useConversation(ctx: CardCtx, a: CardAct) {
  const { id, gw, demo, core } = ctx;
  const askStatus = (text?: string): Promise<ActionResult> => a.act("ask", { kind: "ask", task: id.value, ...(text?.trim() ? { text: text.trim() } : {}) });
  const sendMessage = (text: string): Promise<ActionResult> => a.act("message", { kind: "message", task: id.value, text });
  const can = computed(() => ({ message: !demo.value && gw.can("message") && !!core.value[id.value]?.view?.exchanges, ask: !demo.value && gw.can("ask") }));
  return { askStatus, sendMessage, can };
}
