import { SESSION_COOKIE } from "../../gateway/login";
import { relayVoice } from "../../gateway/relay-voice";
import { respondVoice } from "../../utils/voice";

// L'installation de la voix (`bin/voice setup` : le venv, Whisper et trois voix, plusieurs Go), lancée en arrière-plan par la passerelle.
export default defineEventHandler(async (event) =>
  respondVoice(event, await relayVoice(useRuntimeConfig().coreUrl as string, "setup", { body: (await readRawBody(event, "utf8")) ?? "", clientIp: getRequestIP(event), session: getCookie(event, SESSION_COOKIE) })));
