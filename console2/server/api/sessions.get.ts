import { relaySessions } from "../gateway/relay";

// Relaie la lecture du cœur (ADR 0007) : 404 si le cœur ne la sert pas (ou en démo mock), 502 s'il ne répond pas.
export default defineEventHandler(async () => {
  const result = await relaySessions(getGateway());
  if (result.status !== 200) throw createError({ statusCode: result.status, statusMessage: result.message, message: result.message });
  return result.body;
});
