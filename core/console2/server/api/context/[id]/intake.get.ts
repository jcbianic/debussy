import { relayUrl } from "../../../gateway/relay";

// Les entrées d'un contexte de production lues au cœur (extension Guildery, contract-guildery/production.ts `ContextIntakeView`, MAPPING.md § 28).
// 404 en démo ou pour un contexte sans entrées, 502 si le cœur ne répond pas. `fresh=1` : le cœur relit GitHub.
const CONTEXT_ID = /^[a-z0-9][a-z0-9-]{0,31}$/;

export default defineEventHandler(async (event) => {
  const id = getRouterParam(event, "id") ?? "";
  if (!CONTEXT_ID.test(id)) throw createError({ statusCode: 400, statusMessage: "Contexte invalide", message: "Contexte invalide" });
  const core = useRuntimeConfig().coreUrl as string;
  const fresh = getQuery(event).fresh === "1" ? "?fresh=1" : "";
  const r = core ? await relayUrl(core, `/api/context/${id}/intake${fresh}`, fetch, "Ce contexte n'a pas d'entrées") : { status: 404 as const, message: "Cette console n'a pas de contextes réels (données simulées)" };
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
