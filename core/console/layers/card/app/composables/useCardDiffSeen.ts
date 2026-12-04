// The files of a card's Diff the Director has seen (card 201, 332), shared by whoever asks for the card: the tab marks them (`v`), the frieze's line counts them.
// The state is Nuxt's (`useState`), so two regions of one page read the same one; the browser keeps it (`localStorage`, per card), read at mounting and never while
// setting up, so that the server and the first draw of the browser agree, and written at each change.
import { cardDiffSeenRead, cardDiffSeenStore, cardDiffSeenWith, type CardDiffSeen } from "../utils/cardDiffSeen";
import type { CardChange } from "../utils/cards";

export function useCardDiffSeen(card: () => string) {
  const all = useState<Record<string, CardDiffSeen>>("card-diff-seen", () => ({}));
  const seen = computed(() => all.value[card()] ?? {});
  const load = () => {
    let kept: CardDiffSeen = {};
    try { kept = cardDiffSeenRead(globalThis.localStorage?.getItem(cardDiffSeenStore(card())) ?? null); } catch { /* a browser that keeps nothing */ }
    all.value = { ...all.value, [card()]: kept };
  };
  const keep = (n: string, s: CardDiffSeen) => {
    try {
      if (Object.keys(s).length) globalThis.localStorage?.setItem(cardDiffSeenStore(n), JSON.stringify(s));
      else globalThis.localStorage?.removeItem(cardDiffSeenStore(n));
    } catch { /* a browser that keeps nothing: what is seen lasts the page */ }
  };
  const mark = (c: CardChange, on: boolean) => {
    const n = card();
    const next = cardDiffSeenWith(seen.value, c, on);
    all.value = { ...all.value, [n]: next };
    keep(n, next);
  };
  onMounted(load);
  watch(card, load);
  return { seen, mark };
}
