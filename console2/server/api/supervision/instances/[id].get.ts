import { relaySupervisorDetail } from "../../../gateway/relay-supervision";

// Le détail d'un superviseur lu au cœur (SUP-16, la fiche du board) : 400 un id invalide, 404 inconnu ou en démo, 502 si le cœur ne répond pas.
export default defineEventHandler(async (event) => {
  const r = await relaySupervisorDetail(useRuntimeConfig().coreUrl as string, String(getRouterParam(event, "id") ?? ""));
  setResponseHeader(event, "cache-control", "no-store");
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
