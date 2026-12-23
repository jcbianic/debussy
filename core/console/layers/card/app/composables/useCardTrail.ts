import type { CardDetail } from "../utils/cards";

/** The trail of the card a route shows, for the layout: it draws the header and the sidebar before the page is set up, so what the page says with
 *  `useCrumbs` comes too late for what the server sends. On the server it reads the card under the page's own key (one request, `readRule`); in the
 *  browser it reads nothing: the page does, and this follows its answer, in Nuxt's payload: `useNuxtData` would count the layout among the key's
 *  readers for good, and the page seen again would decide on the answer it kept (STALE, ADR 0102). */
export function useCardTrail(card: () => string, server: boolean = import.meta.server) {
  const tongue = useTongue(), api = useCardsApi(), route = useRoute(), payload = useNuxtApp().payload;
  if (server && card()) useRead(`card-${card()}`, () => api.detail(card()), { fresh: true });
  return computed(() => {
    const read = card() ? (payload.data[`card-${card()}`] as CardDetail | undefined) : undefined;
    return read ? { path: route.path, crumbs: cardTrail(read.card, read.board_name, tongue.value, cardMother(read)) } : null;
  });
}
