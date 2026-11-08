import { relayDebussyGet } from "../../../gateway/relay-debussy";

// Une session Debussy (ADR 0013, `get`) : la ligne, ses runs, ses messages et `steps` étapes du transcript. 404 si inconnue.
export default defineEventHandler(async (event) =>
  respondDebussy(event, await relayDebussyGet(useRuntimeConfig().coreUrl as string, getRouterParam(event, "name", { decode: true }) ?? "", getQuery(event).steps, debussyWho(event))));
