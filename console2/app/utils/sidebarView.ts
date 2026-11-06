// Ce que la barre latérale décide d'afficher, sans Vue ni route : quel lien est « ici », les releases en cours sous Releases, les liens de la section de
// l'instance. Le composable (composables/useSidebarOrchestrator) lit la route, les cartes et les releases, et lui passe des faits.
import type { SidebarLinkView } from "../../contract-guildery/extensions.ts";
import type { Card } from "../data/types.ts";
import { needsHuman } from "./home.ts";
import { isRunning, type Release } from "./releases.ts";

// Un lien est « ici » sur sa page ou sous elle.
export const pathIsOn = (path: string, to: string): boolean => path === to || path.startsWith(to + "/");

// La release dont on est sur la page (/releases/<id>), qui déplie d'office la liste des releases en cours.
export const releaseIdOfPath = (path: string): string | null => { const m = /^\/releases\/([^/]+)/.exec(path); return m ? decodeURIComponent(m[1]!) : null; };

// Les releases en cours : leur version (celle lue au cœur, sinon la leur, sinon leur id) et ce qui y attend l'humain, par version croissante.
export type RunningRelease = { id: string; title: string; version: string; waiting: number };
export function runningReleases(releases: Release[], versions: Record<string, string>, waitingOf: (r: Release) => unknown[]): RunningRelease[] {
  return releases.filter(isRunning)
    .map((r) => ({ id: r.id, title: r.title, version: versions[r.id] ?? r.version ?? r.id, waiting: waitingOf(r).length }))
    .sort((a, b) => a.version.localeCompare(b.version, undefined, { numeric: true }));
}

// Un lien de la section de l'instance est « ici » : un lien de contexte, sur le board de production filtré par ce contexte ; un lien de page, sur sa page.
export const sectionLinkHere = (l: SidebarLinkView, path: string, contextFilter: string): boolean =>
  l.context ? path === "/board/production" && contextFilter === l.context : pathIsOn(path, l.to.split("?")[0]!);

// Le badge d'un lien de contexte : ses cartes qui attendent l'humain, comme ceux des boards.
export const sectionWaiting = (cards: Pick<Card, "context" | "step" | "blocked" | "waitingDirector" | "orchestrated">[], contextId: string): number =>
  cards.filter((c) => c.context === contextId && needsHuman(c)).length;
