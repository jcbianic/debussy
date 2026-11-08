import { SESSION_COOKIE } from "../../gateway/login";
import { relayVoice } from "../../gateway/relay-voice";
import { respondVoice } from "../../utils/voice";

// Le lecteur à voix haute réveillé, sans l'attendre : 204 tout de suite.
export default defineEventHandler(async (event) =>
  respondVoice(event, await relayVoice(useRuntimeConfig().coreUrl as string, "warm", { body: (await readRawBody(event, "utf8")) ?? "", clientIp: getRequestIP(event), session: getCookie(event, SESSION_COOKIE) })));
