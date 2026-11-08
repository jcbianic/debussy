import { relayDebussyCreate } from "../../gateway/relay-debussy";

// Créer une session Debussy (ADR 0013, `tell` avec les options de départ) : le Told du cœur, ou son refus (400, 403, 409, 404, 502) tel quel.
export default defineEventHandler(async (event) =>
  respondDebussy(event, await relayDebussyCreate(useRuntimeConfig().coreUrl as string, await readRawBody(event, "utf8"), debussyWho(event))));
