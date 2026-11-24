// Which way a page of a card arrives (card 140): by the right when it comes from another card, nothing otherwise (a board, the Accueil, an artifact's page,
// the same card with another tab or another query). By the left when the history went back (the browser's Previous, Alt+←):
// the way follows the history, not the hierarchy.
type Where = { name?: unknown; params: Record<string, unknown> };

/** The number of the card a route shows, `null` for any other route (an artifact's page is not a card's). */
export function cardRouteNumber(route: Where): string | null {
  return route.name === "cards-id" ? String(route.params.id) : null;
}

/** How the page of `to` arrives from `from`: between two different cards `"back"` when the history went back, else `"forward"`; `null` everywhere else. */
export function cardMove(from: Where, to: Where, back = false): "forward" | "back" | null {
  const a = cardRouteNumber(from);
  const b = cardRouteNumber(to);
  return a !== null && b !== null && a !== b ? (back ? "back" : "forward") : null;
}
