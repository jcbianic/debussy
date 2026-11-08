import { relaySessionThread } from "../../../gateway/relay";

// Le fil d'une session (écart local n° 2), lu au cœur en lecture seule. Comme le détail : 400 si l'identifiant est invalide (avant tout
// relais), 404 si la session est inconnue ou non exposée, 502 si le cœur ne répond pas.
export default defineEventHandler(async (event) => {
  const id = getRouterParam(event, "id", { decode: true }) ?? "";
  const result = await relaySessionThread(getGateway(), id);
  if (result.status !== 200) throw createError({ statusCode: result.status, statusMessage: result.message, message: result.message });
  return result.body;
});
