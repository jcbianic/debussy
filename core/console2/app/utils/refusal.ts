import type { CommandError } from "@contract";

// Le refus d'une commande par le cœur, dit en français : le libellé du code, puis le message du cœur.
const REFUSAL: Record<CommandError["code"], string> = {
  invalid: "Refusé par le cœur", conflict: "Plus possible dans l'état actuel de la carte", unsupported: "Ce cœur ne sait pas encore faire cela", unavailable: "Le cœur est injoignable pour l'instant, réessaie",
};
export const refusal = (e: CommandError) => `${REFUSAL[e.code]} : ${e.message}`;
