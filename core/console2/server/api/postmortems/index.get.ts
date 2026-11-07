import { relayPostmortems } from "../../gateway/relay-postmortems";

// Les post-mortems des superviseurs lus au cœur (SUP-16, contrat de SUP-17) : 400 un filtre que le cœur refuse (son message), 404 en démo
// ou un cœur d'avant SUP-17, 502 s'il ne répond pas.
export default defineEventHandler(async (event) => {
  const r = await relayPostmortems(useRuntimeConfig().coreUrl as string, getQuery(event));
  setResponseHeader(event, "cache-control", "no-store");
  if (r.status !== 200) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  return r.body;
});
