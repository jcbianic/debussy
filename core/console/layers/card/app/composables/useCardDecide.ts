// A verdict taken on a card: sent to its board's decision, then `refresh` (what the caller reads again). Shared by the card's page (useCard)
// and the layout's panel (useCardDecidePanel), which both decide the same way. `decide` is true when the verdict went through; otherwise
// the core's why is in `deciding.failure`.
import type { CardChoice } from "../utils/cards";

export function useCardDecide(id: () => string, refresh: () => Promise<unknown>) {
  const api = useCardsApi();
  const deciding = useAct();
  const decide = (choice: CardChoice) => deciding.run(async () => { await api.decide(id(), choice); await refresh(); });
  return { deciding, decide };
}
