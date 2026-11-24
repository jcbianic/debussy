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
  router.beforeEach((to, from) => { to.meta.cardMove = cardMove(from, to, back); back = false; });
});
