import { relaySettings } from "../gateway/relay";

// Relaie la configuration effective du cœur (ADR 0012) : 404 si le cœur ne la sert pas (ou en démo mock), 502 s'il ne répond pas.
export default defineEventHandler(async () => {
  const result = await relaySettings(getGateway());
  if (result.status !== 200) throw createError({ statusCode: result.status, statusMessage: result.message, message: result.message });
  return result.body;
});
