// Le modèle de la brique Carte côté console, sans Vue ni Nuxt : les formes de la passerelle (générées depuis son OpenAPI, voir
// app/utils/gateway.gen.ts) et les règles d'affichage. Testé par `pnpm test`. Une carte est une coquille générique : son état est un
// mot que la console montre tel quel, sans lui donner de sens : c'est son board qui admet ou refuse
// un état (côté domaine), et la console montre son refus.
import type { Schemas } from "~/utils/gateway.gen";

export type CardView = Schemas["CardView"];
export type EntryView = Schemas["EntryView"];
/** Une session que la carte possède, telle que la passerelle la donne. */
export type OwnedSession = Schemas["SessionView"];
export type CardDetail = Schemas["CardDetail"];
export type CardListing = Schemas["CardListing"];
/** Le board où l'on voit une carte : la page de ses cartes ; une carte sans board est vue parmi les cartes. */
export const cardHome = (c: Pick<CardView, "board">) => (c.board ? `/boards/${encodeURIComponent(c.board)}` : "/cards");

/** La page d'une carte : dans son board (elle s'y crée et s'y voit), ou parmi les cartes quand elle n'en a pas. */
export const cardPath = (c: Pick<CardView, "id" | "board">) => (c.board ? `${cardHome(c)}/cards/${c.id}` : `/cards/${c.id}`);

/** Une ligne de journal en mots. */
export function cardEntryText(e: EntryView): string {
  if (e.kind === "created") return `a créé la carte « ${e.text} »`;
  return `a passé l'état à ${e.text}`;
}
