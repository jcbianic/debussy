import { relaySupervision } from "../gateway/relay-supervision";

// La supervision lue au cœur (SUP-12, extension Guildery). 404 en démo ou si le cœur ne la sert pas, 502 s'il ne répond pas.
export default defineEventHandler(async (event) => {
  const r = await relaySupervision(useRuntimeConfig().coreUrl as string);
  setResponseHeader(event, "cache-control", "no-store");
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
