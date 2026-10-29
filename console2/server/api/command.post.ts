import { ContractError, parseCommand, type CommandError } from "../../contract/contract";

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
    const receipt = await getGateway().send(command);
    setResponseStatus(event, receipt.ok ? 200 : STATUS[receipt.error.code]);
    return receipt;
  } catch (error) {
    console.error("Console : commande en panne", error);
    setResponseStatus(event, 503);
    return { ok: false, error: { code: "unavailable", message: "le cœur ne répond pas" } };
  }
});
