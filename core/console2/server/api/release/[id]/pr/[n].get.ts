import { relayReleasePull } from "../../../../gateway/relay-releases";

// La fiche d'une PR de la release lue au cœur (extension Guildery) : lecture seule.
export default defineEventHandler(async (event) => {
  const r = await relayReleasePull(useRuntimeConfig().coreUrl as string, getRouterParam(event, "id") ?? "", getRouterParam(event, "n") ?? "");
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
