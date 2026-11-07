import { ContractError, parseCommand, type CommandError, type Command, type Receipt } from "../../contract/contract";
import { isMailCommandKind, parseMailCommand, type MailCommand } from "../../contract-guildery/mail";
import { isExtensionCommandKind, parseExtensionCommand, type ExtensionCommand } from "../../contract-guildery/switches";
import { SessionRequired, type SendContext } from "../gateway/http-gateway";
import { SESSION_COOKIE } from "../gateway/login";

const STATUS: Record<CommandError["code"], number> = { invalid: 400, conflict: 409, unsupported: 501, unavailable: 503 };

// Valide la commande avant de la transmettre ; le statut HTTP suit le code du reçu, le corps est toujours un reçu.
export default defineEventHandler(async (event) => {
  let command: Command | ExtensionCommand | MailCommand;
  try {
    const raw = await readBody(event);
    // Les commandes de l'extension Guildery (interrupteurs, machine, courrier) ont leur propre validation ; le contrat vendu n'en connaît aucune.
    const kind = (raw as { kind?: unknown } | null)?.kind;
    command = isExtensionCommandKind(kind) ? parseExtensionCommand(raw) : isMailCommandKind(kind) ? parseMailCommand(raw) : parseCommand(raw);
  } catch (error) {
    setResponseStatus(event, 400);
    return { ok: false, error: { code: "invalid", message: (error as Error).message, ...(error instanceof ContractError && error.field ? { field: error.field } : {}) } };
  }
  try {
    // L'IP du navigateur (adresse du socket, jamais un en-tête du client) : le cœur décide si cette machine peut trancher.
    const gateway = getGateway() as { send(command: Command | ExtensionCommand | MailCommand, context?: SendContext): Promise<Receipt> };
    const receipt = await gateway.send(command, { clientIp: getRequestIP(event), session: getCookie(event, SESSION_COOKIE) });
    setResponseStatus(event, receipt.ok ? 200 : STATUS[receipt.error.code]);
    return receipt;
  } catch (error) {
    if (error instanceof SessionRequired) {
      // La passerelle revérifie la session à chaque écriture : le cache de 5 s du garde a pu l'admettre trop tard.
      setResponseStatus(event, 401);
      return { ok: false, error: { code: "conflict", message: "login required" } };
    }
    console.error("Console : commande en panne", error);
    setResponseStatus(event, 503);
    return { ok: false, error: { code: "unavailable", message: "le cœur ne répond pas" } };
  }
});
