// What the router tells the page of a card on its way in: `to.meta.cardMove`, from `cardMove` (utils/cardMove.ts), which holds the whole rule; the page's
// frame reads it once when it is created. In the browser only: the first load, server rendering included, has no page to come from.
declare module "vue-router" {
  interface RouteMeta { cardMove?: "forward" | "back" | null }
}

// The history says the direction of a popstate (`info.direction`) before the guards, which are asynchronous, run: read here, spent by the next guard.
export default defineNuxtPlugin(() => {
  const router = useRouter();
  let back = false;
  router.options.history.listen((_to, _from, info) => { back = info.direction === "back"; });
  const frozen = useCardColumnSuite();   // the column walked (card 497): it gives the direction of a step, and ends with the walk, when the route is no card's
  router.beforeEach((to, from) => {
    to.meta.cardMove = cardMove(from, to, back, frozen.value?.rows.map((r) => r.id));
    back = false;
    if (cardRouteNumber(to) === null) frozen.value = null;
  });
});
