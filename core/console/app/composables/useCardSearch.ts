// The palette's cards (ADR 0031): what the gateway's search finds for the term typed, a few at a time (the ledger alone, no journal read).
// Under 2 characters that are not a number (`7`, `#7`), nothing is asked and the list is emptied at once; otherwise it waits 150 ms of
// quiet, drops the request it overtakes, and keeps only the answer to the last one asked (a sequence number: right even if the drop fails).
// The last answer stays shown while the next is asked, so that the group does not blink. A failure shows no card and throws nothing.
import type { FoundCard } from "../utils/keys.ts";

const WAIT = 150;
const askable = (term: string) => term.length >= 2 || /^#?\d$/.test(term);

export function useCardSearch(term: Ref<string>) {
  const gateway = useGateway();
  const cards = shallowRef<FoundCard[]>([]);
  const answered = ref(false);   // a search came back for the term: « no card » is then a fact, not a wait
  let seq = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let abort: AbortController | undefined;
  const clear = () => { cards.value = []; answered.value = false; };
  const ask = async (q: string, mine: number) => {
    abort = new AbortController();
    try {
      const out = await gateway<{ cards: FoundCard[] }>("/api/cards/search", { query: { q, limit: 8 }, signal: abort.signal });
      if (mine !== seq) return;
      cards.value = out.cards;
      answered.value = true;
    } catch {
      if (mine === seq) clear();
    }
  };
  watch(term, (value) => {
    const q = value.trim();
    clearTimeout(timer);
    abort?.abort();
    const mine = ++seq;
    if (!askable(q)) return clear();
    timer = setTimeout(() => void ask(q, mine), WAIT);
  });
  onScopeDispose(() => { clearTimeout(timer); abort?.abort(); seq++; });
  return { cards, answered };
}
