// The page a click asked for, from the click until it is drawn. Nuxt keeps the page left, and its route, until the next one has what it draws (Suspense): on a loaded
// machine nothing answered the click for seconds. The layout reads `to` for what it draws of a place (the sidebar's current entry, the crumbs), which so answers at once,
// and covers the page left by the frame of the one to come (`<AppArrival>`) when it is `late`: a page that comes sooner is drawn straight, with no flash between.
import type { RouteLocationNormalized } from "vue-router";

/** How long a page may take before its frame is drawn: under it, a frame then a page is two changes where the eye wants one. */
const LATE_MS = 120;

type Place = Pick<RouteLocationNormalized, "path" | "name" | "params" | "meta">;
type Router = Pick<ReturnType<typeof useRouter>, "beforeEach" | "afterEach" | "onError" | "currentRoute">;
type Hook = (name: "page:finish" | "page:loading:end", then: () => void) => () => void;

export function useArrival(router: Router = useRouter(), hook: Hook = useNuxtApp().hook as Hook) {
  const to = shallowRef<Place | null>(null);
  const late = ref(false);
  let timer: ReturnType<typeof setTimeout> | undefined;
  const over = () => { clearTimeout(timer); late.value = false; to.value = null; };
  const gaveUp = (asked: Place) => { if (to.value?.path === asked.path) over(); };   // a click left for another says its end after the other's start
  const drawn = () => { if (to.value && router.currentRoute.value.path === to.value.path) over(); };
  onMounted(() => {
    const off = [
      router.beforeEach((next, from) => {
        if (next.path === from.path) return;   // a filter, a tab: the page stays
        to.value = next;
        if (late.value) return;   // already covered: the frame changes its name
        clearTimeout(timer);
        timer = setTimeout(() => { late.value = true; }, LATE_MS);
      }),
      router.afterEach((next, _from, failure) => { if (failure) gaveUp(next); }),
      router.onError((_error, next) => gaveUp(next)),
      hook("page:finish", drawn),
      hook("page:loading:end", drawn),   // a path whose page is the one shown: no Suspense, so no `page:finish`
    ];
    onBeforeUnmount(() => { over(); for (const stop of off) stop(); });
  });
  return { to, late };
}
