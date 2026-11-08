// Le relais BFF, en un seul module : le navigateur ne parle qu'à la console, qui relaie le cœur (la passerelle Python) sans rien décider.
// Deux entrées, une seule forme de réponse (`Relayed`) et une seule façon de dire une panne ou une route absente :
//  - `relay(read, missing)` : par le seam `ConsoleGateway` (hôte, sessions, consommation, réglages) ;
//  - `relayUrl(base, path, doFetch, notFound)` : par une URL du cœur (releases, courrier, interrupteurs).
// Logique pure (sans Nitro) pour être testée ; les routes `server/api/**` n'en sont que la peau.
import type { ConsoleGateway } from "../../contract/contract.ts";
import { Unsupported, routeMissing, unreachable } from "./errors.ts";

// Même forme que celle acceptée par le cœur (`SESSION_ID` de http.ts) : `s-<hex>`, un UUID, ou `<tâche>:<profil>:<n>`.
export const SESSION_ID = /^[a-z0-9][a-z0-9_:.-]{0,127}$/i;

export type Relayed = { status: 200; body: unknown } | { status: 400 | 404 | 501 | 502; message: string };

export async function relay(read: () => Promise<unknown>, missing: string): Promise<Relayed> {
  try {
    const body = await read();
    return body === undefined ? { status: 404, message: missing } : { status: 200, body };
  } catch (error) {
    if (error instanceof Unsupported) return { status: error.status === 501 ? 501 : 404, message: error.message };
    return unreachable(error);
  }
}

// Une URL du cœur : 404 = ce cœur ne la sert pas (`notFound`), 405/501 = route non servie (501), autre refus ou silence = 502.
export async function relayUrl(base: string, path: string, doFetch: typeof fetch, notFound: string): Promise<Relayed> {
  try {
    const response = await doFetch(`${base.replace(/\/+$/, "")}${path}`, { headers: { accept: "application/json" } });
    if (response.status === 404) { await response.body?.cancel(); return { status: 404, message: notFound }; }
    if (routeMissing(response.status)) { await response.body?.cancel(); return { status: 501, message: `Ce cœur ne sert pas ${path}` }; }
    if (!response.ok) { await response.body?.cancel(); return { status: 502, message: `Le cœur répond ${response.status} sur ${path}` }; }
    return { status: 200, body: await response.json() };
  } catch (error) {
    return unreachable(error);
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

// Les fichiers qui définissent le board « self », en lecture seule (extension Guildery, passerelle `GET /api/board/{kind}/files` et `/file?path=`).
// Le kind et le chemin sont validés ici, avant tout appel au cœur ; sans cœur (démo), 404 ; le 404 du cœur (hors liste, refusé) est relayé, une panne devient 502.
export const BOARD_KIND = "self";
export const BOARD_FILE_PATH = /^core\/etc\/[a-z0-9][a-z0-9-]*\.(json|ya?ml|md)$/;
const NO_BOARD_FILES = "Cette console n'a pas de fichiers de board réels (données simulées)";

export function relayBoardFiles(coreUrl: string, kind: string, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (kind !== BOARD_KIND) return Promise.resolve({ status: 400, message: "Board invalide" });
  return coreUrl ? relayUrl(coreUrl, `/api/board/${BOARD_KIND}/files`, doFetch, "Ce board n'a pas de fichiers") : Promise.resolve({ status: 404, message: NO_BOARD_FILES });
}

export function relayBoardFile(coreUrl: string, kind: string, path: string, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (kind !== BOARD_KIND) return Promise.resolve({ status: 400, message: "Board invalide" });
  if (!BOARD_FILE_PATH.test(path)) return Promise.resolve({ status: 400, message: "Chemin de fichier invalide" });
  return coreUrl ? relayUrl(coreUrl, `/api/board/${BOARD_KIND}/file?path=${encodeURIComponent(path)}`, doFetch, "Fichier introuvable") : Promise.resolve({ status: 404, message: NO_BOARD_FILES });
}

// Le board décrit (colonnes, étapes, conditions d'entrée et de sortie, `GET /api/board/{kind}/flow`) : mêmes refus que les fichiers, le 404 du cœur est relayé.
export function relayBoardFlow(coreUrl: string, kind: string, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (kind !== BOARD_KIND) return Promise.resolve({ status: 400, message: "Board invalide" });
  return coreUrl ? relayUrl(coreUrl, `/api/board/${BOARD_KIND}/flow`, doFetch, "Ce board n'est pas décrit") : Promise.resolve({ status: 404, message: NO_BOARD_FILES });
}
