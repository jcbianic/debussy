import { relaySettingsSchema } from "../../gateway/relay";

// Relaie le schéma des réglages du cœur (ADR 0012) : 404 si le cœur ne le sert pas (ou en démo mock), 502 s'il ne répond pas.
export default defineEventHandler(async () => {
  const result = await relaySettingsSchema(getGateway());
  if (result.status !== 200) throw createError({ statusCode: result.status, statusMessage: result.message, message: result.message });
  return result.body;
});
