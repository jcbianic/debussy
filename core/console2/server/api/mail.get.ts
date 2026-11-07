import { relayMail } from "../gateway/relay-mail";

// Le courrier du Directeur lu au cœur (lot F1, extension Guildery). 404 en démo ou si le cœur ne le sert pas, 502 s'il ne répond pas.
export default defineEventHandler(async () => {
  const r = await relayMail(useRuntimeConfig().coreUrl as string);
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
