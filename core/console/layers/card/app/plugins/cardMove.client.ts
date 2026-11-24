// What the router tells the page of a card on its way in: `to.meta.cardMove`, from `cardMove` (utils/cardMove.ts), which holds the whole rule; the page's
// frame reads it once when it is created. In the browser only: the first load, server rendering included, has no page to come from.
declare module "vue-router" {
  interface RouteMeta { cardMove?: "forward" | null }
}

export default defineNuxtPlugin(() => {
  useRouter().beforeEach((to, from) => { to.meta.cardMove = cardMove(from, to); });
});
