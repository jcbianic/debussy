import { relayDebussyStop } from "../../../../gateway/relay-debussy";

// Arrêter une session Debussy (ADR 0013, `stop`, raison facultative) : la ligne de la session après l'arrêt.
export default defineEventHandler(async (event) =>
  respondDebussy(event, await relayDebussyStop(useRuntimeConfig().coreUrl as string, getRouterParam(event, "name", { decode: true }) ?? "", await readRawBody(event, "utf8"), debussyWho(event))));
