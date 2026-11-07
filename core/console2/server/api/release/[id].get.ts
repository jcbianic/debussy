import { relayRelease } from "../../gateway/relay-releases";

// Le détail d'une release lu au cœur (extension Guildery).
export default defineEventHandler(async (event) => {
  const r = await relayRelease(useRuntimeConfig().coreUrl as string, getRouterParam(event, "id") ?? "");
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
