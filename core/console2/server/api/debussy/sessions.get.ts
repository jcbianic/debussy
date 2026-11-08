import { relayDebussyList } from "../../gateway/relay-debussy";

// Les sessions Debussy (ADR 0013, `list`) : les actives, ou toutes (`all=1`), avec la capacité. 404 en démo, 400 sur un filtre illisible.
export default defineEventHandler(async (event) =>
  respondDebussy(event, await relayDebussyList(useRuntimeConfig().coreUrl as string, getQuery(event), debussyWho(event))));
