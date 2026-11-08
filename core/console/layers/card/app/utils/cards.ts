// Le modèle de la brique Carte côté console, sans Vue ni Nuxt : les formes de la passerelle (elles miroitent
// core/domain/debussy/card/views.py) et les règles d'affichage. Testé par `pnpm test`. Une carte est une coquille générique : son état
// est un mot que la console montre tel quel, sans lui donner de sens : c'est son board qui admet ou refuse un état (côté domaine), et la console montre son refus.

export interface CardView { id: number; title: string; brief: string; board: string; state: string; created_at: string; updated_at: string; requester: string }
export interface EntryView { id: number | null; at: string; actor: string; kind: "created" | "state"; text: string }
/** Une session que la carte possède, telle que la passerelle la donne (les champs que la brique Carte montre). */
export interface OwnedSession { id: string; name: string; status: string; title: string; role: string; archived: boolean; started_at: string }
export interface CardDetail { card: CardView; journal: EntryView[]; sessions: OwnedSession[] }
export interface CardListing { cards: CardView[]; total: number }
/** Le formulaire de création d'une carte, et ce que la passerelle en reçoit (POST /cards). */
export interface NewCard { title: string; brief: string; board: string; state: string }

export const emptyNewCard = (): NewCard => ({ title: "", brief: "", board: "", state: "" });

/** Un titre non vide suffit à créer une carte ; le reste est facultatif. */
export const canCreateCard = (f: NewCard) => f.title.trim().length > 0;

/** Ce que la passerelle reçoit : les champs taillés. */
export const toCardRequest = (f: NewCard): NewCard => ({ title: f.title.trim(), brief: f.brief.trim(), board: f.board.trim(), state: f.state.trim() });

/** Une ligne de journal en mots. */
export function cardEntryText(e: EntryView): string {
  if (e.kind === "created") return `a créé la carte « ${e.text} »`;
  return `a passé l'état à ${e.text}`;
}
