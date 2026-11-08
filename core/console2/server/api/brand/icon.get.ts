import { sendStream } from "h3";
import { relayBrandIcon } from "../../gateway/artifact";
import type { RelayingGateway } from "../../gateway/artifact";

// Relaie l'icône que l'instance déclare (brand/brand.json) : le navigateur ne parle qu'à la console.
// 404 si l'instance n'en déclare pas (ou en démo mock), 502 si le cœur ne répond pas.
export default defineEventHandler(async (event) => {
  const result = await relayBrandIcon(getGateway() as RelayingGateway);
  if (result.status !== 200) throw createError({ statusCode: result.status, statusMessage: result.message, message: result.message });
  for (const [name, value] of Object.entries(result.headers)) setResponseHeader(event, name, value);
  if (!result.body) return "";
  return sendStream(event, result.body);
});
