export default defineEventHandler(async (event) => {
  try {
    return await getGateway().snapshot();
  } catch (error) {
    const e = error as Error & { cause?: { code?: string } };
    // « fetch failed » seul ne dit rien : on ajoute la cause réseau (ECONNREFUSED…) et l'adresse visée.
    const cause = e.cause?.code ? ` (${e.cause.code})` : "";
    throw createError({ statusCode: 502, statusMessage: "Le cœur ne répond pas", message: `Aucune réponse de ${useRuntimeConfig().coreUrl || "la passerelle"} : ${e.message}${cause}` });
  }
});
