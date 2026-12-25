// The palette's search over the cards: asks as the term is typed (`asTyped`), and an answer to a term that is no longer the one typed is not shown.
import type { FoundCard } from "../utils/keys.ts";
import { asTyped } from "../utils/typing.ts";

const askable = (term: string) => term.length >= 2 || /^#?\d$/.test(term);

export function useCardSearch(term: Ref<string>) {
  const gateway = useGateway();
  const cards = shallowRef<FoundCard[]>([]);
  const answered = ref(false);   // a search came back for the term: « no card » is then a fact, not a wait
  const typing = () => term.value.trim();
  const clear = () => { cards.value = []; answered.value = false; };
  const { typed, stop } = asTyped(async (signal) => {
    const q = typing();
    try {
      const out = await gateway<{ cards: FoundCard[] }>("/api/cards/search", { query: { q, limit: 8 }, signal });
      if (q !== typing()) return;
      cards.value = out.cards;
      answered.value = true;
    } catch {
      if (q === typing()) clear();
    }
  });
  watch(term, () => { if (askable(typing())) return typed(); stop(); clear(); });
  onScopeDispose(stop);
  return { cards, answered };
}
