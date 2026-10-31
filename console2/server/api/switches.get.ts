import { relaySwitches } from "../gateway/relay-switches";

// L'état des interrupteurs lu au cœur (extension Guildery). 404 en démo ou si le cœur ne les sert pas, 502 s'il ne répond pas.
export default defineEventHandler(async () => {
  const r = await relaySwitches(useRuntimeConfig().coreUrl as string);
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
