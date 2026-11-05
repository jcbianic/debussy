import { relayPostmortem } from "../../gateway/relay-postmortems";

// Un post-mortem lu au cœur (SUP-16, contrat de SUP-17) : son JSON et son markdown. 400 un id invalide, 404 inconnu ou non servi, 502 muet.
export default defineEventHandler(async (event) => {
  const r = await relayPostmortem(useRuntimeConfig().coreUrl as string, String(getRouterParam(event, "id") ?? ""));
  setResponseHeader(event, "cache-control", "no-store");
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
