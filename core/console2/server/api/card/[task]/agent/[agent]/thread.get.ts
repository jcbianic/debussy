import { relayAgentThread } from "../../../../../gateway/relay-dag";

// Le fil en lecture seule d'un sous-agent d'une carte orchestrée. Les deux identifiants sont validés avant tout appel au cœur ; 404 pour un agent inconnu.
export default defineEventHandler(async (event) => {
  const r = await relayAgentThread(useRuntimeConfig().coreUrl as string, getRouterParam(event, "task") ?? "", getRouterParam(event, "agent") ?? "");
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
