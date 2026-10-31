import type { Receipt } from "../../contract/contract";
import type { ReleaseCommand } from "../../contract-guildery/releases";

// Envoie une commande de release à la console (POST /api/command, comme useGateway.post) et rend son reçu. Un refus revient dans le reçu.
export function useGrillWrite() {
  return async function sendRelease(command: ReleaseCommand): Promise<Receipt> {
    try { return (await $fetch<Receipt>("/api/command", { method: "POST", body: command, headers: { "X-Guildery": "1" }, ignoreResponseError: true })) as Receipt; }
    catch (e) { return { ok: false, error: { code: "unavailable", message: (e as Error).message } }; }
  };
}
