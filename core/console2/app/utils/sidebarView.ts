// Ce que la barre latérale décide d'afficher, sans Vue ni route : quel lien est « ici », les liens de la section de
// l'instance. Le composable (composables/useSidebarOrchestrator) lit la route et les cartes, et lui passe des faits.
import type { SidebarLinkView } from "../../contract-guildery/extensions.ts";
import type { Card } from "../data/types.ts";
import { needsHuman } from "./home.ts";

// Un lien est « ici » sur sa page ou sous elle.
export const pathIsOn = (path: string, to: string): boolean => path === to || path.startsWith(to + "/");

// Un lien de la section de l'instance est « ici » : un lien de contexte, sur le board de production filtré par ce contexte ; un lien de page, sur sa page.
export const sectionLinkHere = (l: SidebarLinkView, path: string, contextFilter: string): boolean =>
  l.context ? path === "/board/production" && contextFilter === l.context : pathIsOn(path, l.to.split("?")[0]!);

// Le badge d'un lien de contexte : ses cartes qui attendent l'humain, comme ceux des boards.
export const sectionWaiting = (cards: Pick<Card, "context" | "step" | "blocked" | "waitingDirector" | "orchestrated">[], contextId: string): number =>
  cards.filter((c) => c.context === contextId && needsHuman(c)).length;
