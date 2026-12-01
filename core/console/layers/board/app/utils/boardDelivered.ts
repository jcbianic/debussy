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

/** The two drawings of the same delivered: the network (the main one, wide screens) or the islands (the phone's). It lives in the URL (`?shape=`). */
export type DeliveredShape = "network" | "islands";
/** Under this width (px) the islands are the default shape. */
export const DELIVERED_NARROW = 760;
type RouteQuery = Record<string, string | (string | null)[] | null | undefined>;

/** The shape the URL asks for; without a valid one, the network, or the islands on a narrow screen. */
export function deliveredShape(query: RouteQuery, narrow: boolean): DeliveredShape {
  const v = Array.isArray(query.shape) ? query.shape[0] : query.shape;
  return v === "network" || v === "islands" ? v : narrow ? "islands" : "network";
}

/** What goes into the URL for a shape: nothing when it is the one the screen gives anyway, so that the address stays plain. */
export const deliveredShapeQuery = (shape: DeliveredShape, narrow: boolean): Record<string, string> => (shape === (narrow ? "islands" : "network") ? {} : { shape });
