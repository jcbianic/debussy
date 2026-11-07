import { relayBoardFlow } from "../../../gateway/relay";

// Le board « self » décrit (colonnes, étapes, conditions), en lecture seule. Le board est validé avant tout appel au cœur ; 404 en démo.
export default defineEventHandler(async (event) => {
  const r = await relayBoardFlow(useRuntimeConfig().coreUrl as string, getRouterParam(event, "kind") ?? "");
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
