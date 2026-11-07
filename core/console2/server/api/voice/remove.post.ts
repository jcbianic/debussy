import { SESSION_COOKIE } from "../../gateway/login";
import { relayVoice } from "../../gateway/relay-voice";
import { respondVoice } from "../../utils/voice";

// La désinstallation de la voix (`bin/voice remove` : le venv, les modèles et les voix, plusieurs Go), lancée par la passerelle. Aucun délai du BFF plus court que le sien (600 s).
export default defineEventHandler(async (event) =>
  respondVoice(event, await relayVoice(useRuntimeConfig().coreUrl as string, "remove", { body: (await readRawBody(event, "utf8")) ?? "", clientIp: getRequestIP(event), session: getCookie(event, SESSION_COOKIE) })));
