import { relayServices } from "../gateway/relay-services";

// Le commit de la passerelle, du cœur et du tick, et la pointe de origin/main, lus au cœur (extension Guildery) ; celui de la console est son propre build.
// 404 en démo ou si le cœur ne la sert pas, 502 s'il ne répond pas.
export default defineEventHandler(async () => {
  const config = useRuntimeConfig();
  const r = await relayServices(config.coreUrl as string, config.public.buildId as string);
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
