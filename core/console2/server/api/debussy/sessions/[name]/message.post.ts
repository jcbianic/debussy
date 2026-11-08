import { relayDebussyMessage } from "../../../../gateway/relay-debussy";

// Dire quelque chose à une session Debussy (ADR 0013, `tell`) : reprise, file d'attente ou mise en attente, selon le cœur.
export default defineEventHandler(async (event) =>
  respondDebussy(event, await relayDebussyMessage(useRuntimeConfig().coreUrl as string, getRouterParam(event, "name", { decode: true }) ?? "", await readRawBody(event, "utf8"), debussyWho(event))));
