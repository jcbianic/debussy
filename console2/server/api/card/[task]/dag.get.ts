import { relayCardDag } from "../../../gateway/relay-dag";

// Le DAG de session d'une carte orchestrée. La tâche est validée avant tout appel au cœur ; 404 pour une carte classique ou inconnue.
export default defineEventHandler(async (event) => {
  const r = await relayCardDag(useRuntimeConfig().coreUrl as string, getRouterParam(event, "task") ?? "");
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
