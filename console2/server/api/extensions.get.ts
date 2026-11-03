import { relayExtensions } from "../gateway/relay-extensions";

// Les extensions de l'instance lues au cœur (extension Guildery). 404 en démo ou si le cœur ne les sert pas, 502 s'il ne répond pas.
export default defineEventHandler(async () => {
  const r = await relayExtensions(useRuntimeConfig().coreUrl as string);
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
