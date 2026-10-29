import { sendStream } from "h3";
import { relayArtifact } from "../../../../gateway/artifact";
import type { RelayingGateway } from "../../../../gateway/artifact";

// Relaie une capture de preuve du cœur (ADR 0006) : le navigateur ne parle qu'à la console.
// 400 pour un chemin dangereux (avant tout relais), 404 si l'artefact n'existe pas (ou en démo mock), 502 si le cœur ne répond pas.
export default defineEventHandler(async (event) => {
  const task = getRouterParam(event, "task") ?? "";
  const path = getRouterParam(event, "path") ?? "";
  const raw = (event.node.req.url ?? "").split("?")[0] ?? "";
  const result = await relayArtifact(getGateway() as RelayingGateway, task, path, raw);
  if (result.status !== 200) throw createError({ statusCode: result.status, statusMessage: result.message, message: result.message });
  for (const [name, value] of Object.entries(result.headers)) setResponseHeader(event, name, value);
  if (!result.body) return "";
  return sendStream(event, result.body);
});
