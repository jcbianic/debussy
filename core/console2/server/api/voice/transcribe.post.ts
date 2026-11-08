import { SESSION_COOKIE } from "../../gateway/login";
import { relayVoice, VOICE_MAX_BYTES } from "../../gateway/relay-voice";
import { respondVoice } from "../../utils/voice";

// La dictée : l'enregistrement en corps, le texte pour le brouillon (jamais envoyé de lui-même) ; ?partial=1&from=<s> : la dictée en direct.
export default defineEventHandler(async (event) => {
  if (Number(getRequestHeader(event, "content-length") ?? 0) > VOICE_MAX_BYTES) return respondVoice(event, { status: 413, message: "enregistrement trop gros (4 Mo au plus)" });
  const body = await readRawBody(event, false);
  const { partial, from } = getQuery(event);
  return respondVoice(event, await relayVoice(useRuntimeConfig().coreUrl as string, "transcribe", { query: { partial, from }, body, clientIp: getRequestIP(event), session: getCookie(event, SESSION_COOKIE) }));
});
