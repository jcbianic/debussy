import { relaySettingsHistory } from "../../gateway/relay";

// Relaie l'historique des réglages (ADR 0012) : 400 si `limit` est hors de 1 à 200, 404 si le cœur ne le sert pas (ou en démo mock), 502 s'il ne répond pas.
export default defineEventHandler(async (event) => {
  const limit = getQuery(event).limit;
  const result = await relaySettingsHistory(getGateway(), typeof limit === "string" ? limit : undefined);
  if (result.status !== 200) throw createError({ statusCode: result.status, statusMessage: result.message, message: result.message });
  return result.body;
});
