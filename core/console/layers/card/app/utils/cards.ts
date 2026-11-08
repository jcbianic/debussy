// Le modèle de la brique Carte côté console, sans Vue ni Nuxt : les formes de la passerelle (générées depuis son OpenAPI, voir
// app/utils/gateway.gen.ts) et les règles d'affichage. Testé par `pnpm test`. Une carte est une coquille générique : son état est un
// mot que la console montre tel quel, sans lui donner de sens : c'est son board qui admet ou refuse
// un état (côté domaine) ; la carte en porte le jugement (ses déplacements), et la console grise un état refusé.
import type { Schemas } from "~/utils/gateway.gen";

export type CardView = Schemas["CardView"];
export type EntryView = Schemas["EntryView"];
/** Une session que la carte possède, telle que la passerelle la donne. */
export type OwnedSession = Schemas["SessionView"];
export type CardDetail = Schemas["CardDetail"];
export type CardListing = Schemas["CardListing"];
/** Un état où la carte peut aller sur son board, et pourquoi le board le refuse maintenant (`refused` ; vide : admis). */
export type CardMove = Schemas["MoveView"];
/** Le formulaire de création d'une carte ; la passerelle en reçoit un `Schemas["NewCard"]` (POST /cards). */
export interface NewCard { title: string; brief: string; board: string; state: string }

export const emptyNewCard = (): NewCard => ({ title: "", brief: "", board: "", state: "" });

/** Un titre non vide suffit à créer une carte ; le reste est facultatif. */
export const canCreateCard = (f: NewCard) => f.title.trim().length > 0;

/** Ce que la passerelle reçoit : les champs taillés. */
export const toCardRequest = (f: NewCard): Schemas["NewCard"] => ({ title: f.title.trim(), brief: f.brief.trim(), board: f.board.trim(), state: f.state.trim() });

/** Un déplacement dans le menu de la carte : son libellé, et la raison du board quand il le refuse. */
export const cardMoveText = (m: CardMove): string => (m.refused ? `${m.label} — ${m.refused}` : m.label);

/** Une ligne de journal en mots. */
export function cardEntryText(e: EntryView): string {
  if (e.kind === "created") return `a créé la carte « ${e.text} »`;
  if (e.kind === "archived") return e.text ? `a archivé la carte : ${e.text}` : "a archivé la carte";
  return `a passé l'état à ${e.text}`;
}
