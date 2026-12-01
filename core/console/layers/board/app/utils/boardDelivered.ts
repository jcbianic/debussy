// What a board delivered, without Vue or Nuxt: the clusters of its Delivered tab as tiles, in the order the domain gave them (`Cards.delivered`, ADR 0111),
// each with its name, its count, its cards and its tint. The console rules nothing here: it places what the brick computed. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";

export type BoardDelivered = Schemas["BoardDelivered"];
export type DeliveredCard = BoardDelivered["cards"][number];

/** The skin's tints (`--sk-tint-*`), given to the named themes in the order they come; the ninth and the cards with no theme stay neutral (`""`). */
export const DELIVERED_TINTS = ["red", "orange", "yellow", "green", "teal", "blue", "violet", "pink"] as const;

export interface DeliveredTile { theme: string; name: string; count: number; tint: string; cards: DeliveredCard[] }

/** The tiles of a board's delivered: one per cluster, the largest first, « Sans thème » last, as the brick ordered them. */
export function deliveredTiles(view: BoardDelivered, { t }: Tongue): DeliveredTile[] {
  let named = 0;
  return view.themes.map(({ theme, cards }) => ({
    theme,
    name: theme || t("board.delivered.noTheme"),
    count: cards,
    tint: theme ? (DELIVERED_TINTS[named++] ?? "") : "",
    cards: view.cards.filter((c) => c.theme === theme),
  }));
}
