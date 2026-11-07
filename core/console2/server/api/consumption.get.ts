import { relayConsumption } from "../gateway/relay";

// Relaie la consommation du cœur (ADR 0009) : 400 si `days` est hors de 1 à 90, 404 si le cœur ne la sert pas (ou en démo mock), 502 s'il ne répond pas.
export default defineEventHandler(async (event) => {
  const days = getQuery(event).days;
  const result = await relayConsumption(getGateway(), typeof days === "string" ? days : undefined);
  if (result.status !== 200) throw createError({ statusCode: result.status, statusMessage: result.message, message: result.message });
  return result.body;
});
