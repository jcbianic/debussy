// Envoyer une commande du cœur pour une carte : un seul envoi à la fois par geste, le reçu dit ce qui s'est passé, le détail est relu (aucun état optimiste).
// Un conflit veut dire que l'état a changé sous nos pieds : on le relit pour montrer le vrai.
import type { Command } from "@contract";
import { refusal } from "~/utils/refusal";
import type { CardCtx } from "./context";
import type { ActionResult } from "./types";

export type CardAct = ReturnType<typeof useCardAct>;

export function useCardAct(ctx: CardCtx) {
  const sending = useState<Record<string, boolean>>("card-sending", () => ({}));
  const keyOf = (key: string) => `${ctx.id.value}:${key}`;
  const isSending = (key: string) => !!sending.value[keyOf(key)];
  const hold = (key: string, on: boolean) => { sending.value = { ...sending.value, [keyOf(key)]: on }; };
  async function act(key: string, command: Command): Promise<ActionResult> {
    if (isSending(key)) return { ok: false, message: "Un envoi est déjà en cours" };
    if (!ctx.gw.can(command.kind)) return { ok: false, message: "Ce cœur n'accepte pas cette action" };
    hold(key, true);
    try {
      const receipt = await ctx.gw.send(command);
      if (!receipt.ok) { if (receipt.error.code === "conflict") await ctx.reloadNow(); return { ok: false, message: refusal(receipt.error) }; }
      await ctx.reloadNow();
      return { ok: true };
    } finally {
      hold(key, false);
    }
  }
  return { act, isSending, hold };
}
