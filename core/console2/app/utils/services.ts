// Instance › Machine › Services : les gestes de redémarrage de la console v2 et de la passerelle (commande `services-restart`). Le calcul est ici, hors de Nuxt, pour être testé.
// La passerelle protège (409 pendant un atterrissage, 409 au second clic) ; le front n'explique que.
import type { ReleaseCommand, ServiceUnit } from "../../contract-guildery/releases.ts";
import { L } from "./labels.ts";

// ── ce sur quoi chaque pièce tourne, face à la pointe de origin/main (GET /api/services, passerelle versions_view.py) ──
export type Relation = { kind: "same" | "ahead" | "behind" | "unknown"; count?: number };
export type Commit = { sha?: string; relation: Relation; stale?: boolean; missing?: number };   // stale : du code de console2/ a changé depuis le build (absent : inconnu) ; missing : les commits de origin/main que la pièce n'a pas
export type BuildState = { state: "building" | "ok" | "failed"; sha: string; at: string; error?: string };   // runtime/console2-build.json
export type ServicesVersions = { remote: { sha?: string; source: "live" | "fetched" | "none"; local?: boolean }; gateway: Commit; core: Commit; console?: Commit; build?: BuildState };
export type ServiceRow = { key: "console2" | "gateway" | "core"; unit: ServiceUnit | undefined; commit: string | null; relation: string | null };

const SHA = /^[0-9a-f]{7,40}$/;

// Le commit du build de la console (public.buildId) envoyé à la passerelle : un SHA seulement (« dev » : une console non construite).
export const consoleBuild = (buildId: string | undefined): string | undefined => (buildId && SHA.test(buildId) ? buildId : undefined);
export const consoleQuery = (buildId: string | undefined): { console: string } | undefined => { const build = consoleBuild(buildId); return build ? { console: build } : undefined; };

export const relationText = (r: Relation): string =>
  r.kind === "same" ? L.services.same : r.kind === "ahead" ? L.services.ahead(r.count ?? 0) : r.kind === "behind" ? L.services.behind(r.count ?? 0) : L.services.gap;

// La pointe de origin/main : le SHA ; « dernier fetch » quand ce n'est pas la lecture en direct ; « inconnu » sans rien.
export const remoteText = (remote: ServicesVersions["remote"] | null | undefined): string =>
  !remote || !remote.sha ? L.services.unknown : remote.source === "fetched" ? `${remote.sha} ${L.services.lastFetch}` : remote.sha;

// Le retard de l'instance sur origin/main (la pastille de l'en-tête) : le plus grand des trois `missing`. « Sans nombre » quand la pointe n'est pas un objet local
// et que les pièces ont un sha ; null hors ligne (fetched/none), à jour, en avance, ou sans vue.
export const lag = (view: ServicesVersions | null): { count: number | null } | null => {
  if (!view || view.remote.source !== "live" || !view.remote.sha) return null;
  const pieces = [view.console, view.gateway, view.core];
  const n = Math.max(0, ...pieces.map((c) => c?.missing ?? 0));
  if (n > 0) return { count: n };
  return view.remote.local === false && pieces.some((c) => c?.sha) ? { count: null } : null;
};

// Les trois lignes du bloc. Le commit de la console est son build (« dev » dit tel quel, sans relation) : il se montre même quand la passerelle ne répond pas ;
// celui de la passerelle et du cœur vient de la vue (null sans elle).
export function serviceRows(view: ServicesVersions | null, buildId: string | undefined): ServiceRow[] {
  const build = consoleBuild(buildId);
  return [
    { key: "console2", unit: "console2", commit: build ? build.slice(0, 7) : buildId || L.services.unknown, relation: build && view?.console ? relationText(view.console.relation) : null },
    { key: "gateway", unit: "gateway", commit: view?.gateway.sha ?? null, relation: view ? relationText(view.gateway.relation) : null },
    { key: "core", unit: undefined, commit: view?.core.sha ?? null, relation: view ? relationText(view.core.relation) : null },
  ];
}

export const servicesCommand = (unit: ServiceUnit, build?: boolean): ReleaseCommand => ({ kind: "services-restart", units: [unit], ...(build ? { build: true as const } : {}) });

// « Reconstruire et redémarrer » : seulement quand la passerelle dit le code de la console changé depuis son build (stale === true, jamais deviné) et que ce build est un SHA (pas « dev »).
export const canRebuild = (view: ServicesVersions | null | undefined, buildId: string | undefined): boolean => view?.console?.stale === true && consoleBuild(buildId) !== undefined;

type Landing = { task: string; title?: string; landing?: { phase: "queued" | "running" } };

// Pourquoi le bouton est désactivé : une carte dont l'atterrissage tourne (`phase: running`). Une carte en file n'empêche rien : null.
export const landingBlock = (cards: readonly Landing[]): string | null => {
  const running = cards.find((c) => c.landing?.phase === "running");
  return running ? L.services.landing(running.title ?? running.task) : null;
};

// /api/health répond 200 même quand le cœur est tombé : `{ ok: false, core: false, reason }`. Pour waitBack, « ok:false » doit être un échec de la sonde, sinon
// une relance de la seule passerelle ne passerait jamais par « tombé » et la page ne se rechargerait pas. La requête est injectée.
export const healthProbe = <T extends { ok?: boolean; reason?: string } | null | undefined>(fetchHealth: () => Promise<T>) => async (): Promise<NonNullable<T>> => {
  const health = await fetchHealth();
  if (!health || !health.ok) throw new Error(health?.reason ?? "le service ne répond pas");
  return health;
};

export const WAIT_BACK_MS = 1000;
export const WAIT_BACK_TRIES = 60;
export const WAIT_BACK_BUILD_TRIES = 900;   // une reconstruction dure des minutes : 15 min d'attente

export const waitTries = (build?: boolean): number => (build ? WAIT_BACK_BUILD_TRIES : WAIT_BACK_TRIES);

// Le service est « revenu » quand la sonde a échoué (il est tombé) puis répond de nouveau : tant qu'elle répond sans avoir échoué, la relance n'a pas commencé
// (elle part une seconde après le reçu). Faux après `tries` essais sans ce retour. `failed` (la reconstruction a échoué : build.state === "failed", rien ne redémarre)
// arrête l'attente avec « failed » dès qu'il est vrai, sauf si le service est déjà revenu. La sonde et l'attente sont injectées : aucun minuteur ici.
export async function waitBack(probe: () => Promise<unknown>, sleep: (ms: number) => Promise<void>, tries: number = WAIT_BACK_TRIES, failed?: () => boolean): Promise<boolean | "failed"> {
  let down = false;
  for (let i = 0; i < tries; i++) {
    try {
      await probe();
      if (down) return true;
    } catch {
      down = true;
    }
    if (failed?.()) return "failed";
    if (i < tries - 1) await sleep(WAIT_BACK_MS);
  }
  return false;
}
