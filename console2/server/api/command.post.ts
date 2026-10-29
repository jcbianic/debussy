import { ContractError, parseCommand, type CommandError, type Command, type Receipt } from "../../contract/contract";
import type { SendContext } from "../gateway/http-gateway";

const STATUS: Record<CommandError["code"], number> = { invalid: 400, conflict: 409, unsupported: 501, unavailable: 503 };

// Valide la commande avant de la transmettre ; le statut HTTP suit le code du reçu, le corps est toujours un reçu.
export default defineEventHandler(async (event) => {
  let command;
  try {
    command = parseCommand(await readBody(event));
  } catch (error) {
    setResponseStatus(event, 400);
    return { ok: false, error: { code: "invalid", message: (error as Error).message, ...(error instanceof ContractError && error.field ? { field: error.field } : {}) } };
  }
  try {
    // L'IP du navigateur (adresse du socket, jamais un en-tête du client) : le cœur décide si cette machine peut trancher.
    const gateway = getGateway() as { send(command: Command, context?: SendContext): Promise<Receipt> };
    const receipt = await gateway.send(command, { clientIp: getRequestIP(event) });
    setResponseStatus(event, receipt.ok ? 200 : STATUS[receipt.error.code]);
    return receipt;
  } catch (error) {
    console.error("Console : commande en panne", error);
    setResponseStatus(event, 503);
    return { ok: false, error: { code: "unavailable", message: "le cœur ne répond pas" } };
  }
});
