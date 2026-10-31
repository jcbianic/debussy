import { sendStream } from "h3";
import { relayReleaseMedia } from "../../gateway/relay-media";

// Une démo de PR (image ou vidéo de bridge/review/) lue au cœur : lecture seule, chemin validé par liste blanche, Range relayé pour la vidéo.
export default defineEventHandler(async (event) => {
  const path = getQuery(event).path;
  const r = await relayReleaseMedia(useRuntimeConfig().coreUrl as string, typeof path === "string" ? path : "", { range: getRequestHeader(event, "range"), ifNoneMatch: getRequestHeader(event, "if-none-match") });
  if ("message" in r) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  for (const [name, value] of Object.entries(r.headers)) setResponseHeader(event, name, value);
  setResponseStatus(event, r.status);
  if (!r.body) return "";
  return sendStream(event, r.body);
});
