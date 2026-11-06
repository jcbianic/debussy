import { relayHostHistory } from "../../gateway/relay-host-history";

// L'historique de la machine lu au cœur (extension Guildery) : ?period=24h|7d|30d (24h par défaut). 400 une autre période, 404 en démo ou si le cœur ne le sert pas, 502 s'il ne répond pas.
export default defineEventHandler(async (event) => {
  const period = getQuery(event).period;
  const r = await relayHostHistory(useRuntimeConfig().coreUrl as string, typeof period === "string" ? period : "24h");
  setResponseHeader(event, "cache-control", "no-store");
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
