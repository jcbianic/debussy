import { relaySession } from "../../gateway/relay";

// Le détail d'une session, lu au cœur (ADR 0007). L'identifiant est validé avant tout relais : 400 s'il est invalide,
// 404 si la session est inconnue, 502 si le cœur ne répond pas.
export default defineEventHandler(async (event) => {
  const id = getRouterParam(event, "id", { decode: true }) ?? "";
  const result = await relaySession(getGateway(), id);
  if (result.status !== 200) throw createError({ statusCode: result.status, statusMessage: result.message, message: result.message });
  return result.body;
});
