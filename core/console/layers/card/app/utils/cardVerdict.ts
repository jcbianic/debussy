// « The verdict band waits »: the one rule the foot of the card's page, the command `d` and the links to the band read (card 560). A decision awaits, no answer is awaited
// before it (cardAnswerAwaited), and the card is not archived. The states of the screen (a box open, the talk) are the dashboard's own.
import { type CardDetail, cardAnswerAwaited } from "./cards.ts";

export const cardVerdictWaits = (d: Pick<CardDetail, "awaited" | "groups" | "card">): boolean =>
  d.awaited.length > 0 && !cardAnswerAwaited(d.groups).length && !d.card.archived_at;
