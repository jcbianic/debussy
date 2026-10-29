// Le détail d'une carte, lu au cœur (ADR 0004). 404 si la tâche est inconnue, 502 si le cœur ne répond pas.
export default defineEventHandler(async (event) => {
  const task = getRouterParam(event, "task") ?? "";
  let detail;
  try {
    detail = await getGateway().card(task);
  } catch (error) {
    const e = error as Error & { cause?: { code?: string } };
    const cause = e.cause?.code ? ` (${e.cause.code})` : "";
    throw createError({ statusCode: 502, statusMessage: "Le cœur ne répond pas", message: `Aucune réponse de ${useRuntimeConfig().coreUrl || "la passerelle"} : ${e.message}${cause}` });
  }
  if (!detail) throw createError({ statusCode: 404, statusMessage: "Carte introuvable", message: `Aucune carte ${task}` });
  return detail;
});
