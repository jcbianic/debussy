import { relayIncidents } from "../gateway/relay-supervision";

// Les incidents lus au cœur (SUP-12) : la requête (days, cause, card, board) suit telle quelle ; un filtre refusé : 400 avec le message du cœur.
export default defineEventHandler(async (event) => {
  const r = await relayIncidents(useRuntimeConfig().coreUrl as string, getQuery(event));
  setResponseHeader(event, "cache-control", "no-store");
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
