import { relayReleasePullDiff } from "../../../../../gateway/relay-releases";

// Le diff d'une PR de la release, lu au cœur dans le checkout local du produit (ctx = 3, fn ou all).
export default defineEventHandler(async (event) => {
  const ctx = getQuery(event).ctx;
  const r = await relayReleasePullDiff(useRuntimeConfig().coreUrl as string, getRouterParam(event, "id") ?? "", getRouterParam(event, "n") ?? "", typeof ctx === "string" ? ctx : undefined);
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
