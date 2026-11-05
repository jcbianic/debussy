import { SESSION_COOKIE } from "../../gateway/login";
import { relayVoice } from "../../gateway/relay-voice";
import { respondVoice } from "../../utils/voice";

// Couper (`{"enabled":false}`) ou rallumer la voix : le drapeau VOICE_OFF posé par la passerelle, rien n'est désinstallé.
export default defineEventHandler(async (event) =>
  respondVoice(event, await relayVoice(useRuntimeConfig().coreUrl as string, "state", { body: (await readRawBody(event, "utf8")) ?? "", clientIp: getRequestIP(event), session: getCookie(event, SESSION_COOKIE) })));
