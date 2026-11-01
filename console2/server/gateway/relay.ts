// Le relais BFF de la machine et des sessions (ADR 0007) : logique pure (sans Nitro) pour être testée ;
// les routes `server/api/host.get.ts`, `sessions.get.ts`, `session/[id].get.ts` et `session/[id]/thread.get.ts` n'en sont que la peau.
import type { ConsoleGateway } from "../../contract/contract.ts";
import { Unsupported } from "./http-gateway.ts";

// Même forme que celle acceptée par le cœur (`SESSION_ID` de http.ts) : `s-<hex>`, un UUID, ou `<tâche>:<profil>:<n>`.
export const SESSION_ID = /^[a-z0-9][a-z0-9_:.-]{0,127}$/i;

export type Relayed = { status: 200; body: unknown } | { status: 400 | 404 | 502; message: string };

async function relay(read: () => Promise<unknown>, missing: string): Promise<Relayed> {
  try {
    const body = await read();
    return body === undefined ? { status: 404, message: missing } : { status: 200, body };
  } catch (error) {
    if (error instanceof Unsupported) return { status: 404, message: error.message };
    const e = error as Error & { cause?: { code?: string } };
    return { status: 502, message: `Le cœur ne répond pas : ${e.message}${e.cause?.code ? ` (${e.cause.code})` : ""}` };
  }
}

export const relayHost = (gateway: ConsoleGateway): Promise<Relayed> =>
  gateway.host ? relay(() => gateway.host!(), "") : Promise.resolve({ status: 404, message: "Cette console n'a pas de mesure de la machine (données simulées)" });

export const relaySessions = (gateway: ConsoleGateway): Promise<Relayed> =>
  gateway.sessions ? relay(async () => ({ sessions: await gateway.sessions!() }), "") : Promise.resolve({ status: 404, message: "Cette console n'a pas de sessions réelles (données simulées)" });

// La consommation sur `days` jours (1 à 90, 7 par défaut) : la même borne que le cœur (`GET /api/consumption`, ADR 0009).
export const MAX_CONSUMPTION_DAYS = 90;
export function relayConsumption(gateway: ConsoleGateway, raw: string | undefined): Promise<Relayed> {
  const days = raw === undefined ? 7 : Number(raw);
  if (!/^\d+$/.test(raw ?? "7") || days < 1 || days > MAX_CONSUMPTION_DAYS) return Promise.resolve({ status: 400, message: `days : entier entre 1 et ${MAX_CONSUMPTION_DAYS}` });
  if (!gateway.consumption) return Promise.resolve({ status: 404, message: "Cette console n'a pas de consommation réelle (données simulées)" });
  return relay(async () => ({ days, rows: await gateway.consumption!(days) }), "");
}

export function relaySession(gateway: ConsoleGateway, id: string): Promise<Relayed> {
  if (!SESSION_ID.test(id)) return Promise.resolve({ status: 400, message: "Identifiant de session invalide" });
  if (!gateway.session) return Promise.resolve({ status: 404, message: "Cette console n'a pas de sessions réelles (données simulées)" });
  return relay(() => gateway.session!(id), `Aucune session ${id}`);
}

// Le fil d'une session (écart local n° 2, `ConsoleGateway.sessionThread`) : mêmes refus que le détail, 400 avant tout relais.
export function relaySessionThread(gateway: ConsoleGateway, id: string): Promise<Relayed> {
  if (!SESSION_ID.test(id)) return Promise.resolve({ status: 400, message: "Identifiant de session invalide" });
  if (!gateway.sessionThread) return Promise.resolve({ status: 404, message: "Cette console n'a pas de sessions réelles (données simulées)" });
  return relay(() => gateway.sessionThread!(id), `Aucune session ${id}`);
}

// Les Réglages en lecture (ADR 0012) : la configuration effective, son schéma et l'historique du dépôt de l'instance. Une console en
// démo (mock) ou un cœur sans `settings-read` répond 404 : la route n'existe pas, rien n'est simulé.
export const relaySettings = (gateway: ConsoleGateway): Promise<Relayed> =>
  gateway.settings ? relay(() => gateway.settings!(), "") : Promise.resolve({ status: 404, message: "Cette console n'a pas de réglages réels (données simulées)" });

export const relaySettingsSchema = (gateway: ConsoleGateway): Promise<Relayed> =>
  gateway.settingsSchema ? relay(() => gateway.settingsSchema!(), "") : Promise.resolve({ status: 404, message: "Cette console n'a pas de schéma de réglages réel (données simulées)" });

// L'historique sur `limit` lignes (1 à 200, 50 par défaut) : la même borne que le cœur (`GET /api/settings/history`).
export const MAX_HISTORY_LIMIT = 200;
export function relaySettingsHistory(gateway: ConsoleGateway, raw: string | undefined): Promise<Relayed> {
  const limit = raw === undefined ? 50 : Number(raw);
  if (!/^\d+$/.test(raw ?? "1") || limit < 1 || limit > MAX_HISTORY_LIMIT) return Promise.resolve({ status: 400, message: `limit : entier entre 1 et ${MAX_HISTORY_LIMIT}` });
  if (!gateway.settingsHistory) return Promise.resolve({ status: 404, message: "Cette console n'a pas d'historique de réglages réel (données simulées)" });
  return relay(async () => ({ entries: await gateway.settingsHistory!(limit) }), "");
}
