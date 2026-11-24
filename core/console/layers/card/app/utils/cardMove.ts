// Which way a page of a card arrives (card 140): by the right when it comes from another card, nothing otherwise (a board, the Accueil, an artifact's page,
// the same card with another tab or another query). The direction back is for a later step: `back` is not read yet.
type Where = { name?: unknown; params: Record<string, unknown> };

/** The number of the card a route shows, `null` for any other route (an artifact's page is not a card's). */
export function cardRouteNumber(route: Where): string | null {
  return route.name === "cards-id" ? String(route.params.id) : null;
}

/** How the page of `to` arrives from `from`: `"forward"` between two different cards, `null` everywhere else. */
export function cardMove(from: Where, to: Where, back = false): "forward" | null {
  void back;
  const a = cardRouteNumber(from);
  const b = cardRouteNumber(to);
  return a !== null && b !== null && a !== b ? "forward" : null;
}
