import { SESSION_COOKIE } from "../../gateway/login";
import { relayVoice } from "../../gateway/relay-voice";
import { respondVoice } from "../../utils/voice";

// La lecture d'un message de Guildery ({thread, message, voice?}) ou d'un échantillon ({sample: true, voice?}) : un WAV en flux. Le texte lu est
// celui du disque de la console, jamais un texte de la page.
export default defineEventHandler(async (event) =>
  respondVoice(event, await relayVoice(useRuntimeConfig().coreUrl as string, "speak", { body: (await readRawBody(event, "utf8")) ?? "", clientIp: getRequestIP(event), session: getCookie(event, SESSION_COOKIE) })));
