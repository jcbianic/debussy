import { relayMailThread } from "../../../gateway/relay-mail";

// Les messages d'une conversation (lot F1). L'identifiant est validé avant tout appel au cœur.
export default defineEventHandler(async (event) => {
  const r = await relayMailThread(useRuntimeConfig().coreUrl as string, getRouterParam(event, "id") ?? "");
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
