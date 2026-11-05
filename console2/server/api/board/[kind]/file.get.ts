import { relayBoardFile } from "../../../gateway/relay";

// Le texte brut d'un de ces fichiers (`?path=operating/pipeline.json`). Board et chemin sont validés avant tout appel au cœur ; 404 en démo.
export default defineEventHandler(async (event) => {
  const path = getQuery(event).path;
  const r = await relayBoardFile(useRuntimeConfig().coreUrl as string, getRouterParam(event, "kind") ?? "", typeof path === "string" ? path : "");
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
