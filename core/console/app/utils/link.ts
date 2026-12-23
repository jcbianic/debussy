// The rule of `<NuxtLink>` (components/NuxtLink.ts), the console's in place of Nuxt's: an `<a>`, drawn by one function, its click heard by one of two that every link shares.
// Nuxt's is two stateful components a link, which resolve its route, and again at each navigation, to say whether it leads to the current page: a board draws 350. Here a link says so
// only when asked (`aria-current-value`). A link that is not to a page of the console (another address, another tab), or that Nuxt UI draws itself (`custom`), is Nuxt's own.
import { h, type Component, type FunctionalComponent } from "vue";
import type { RouteLocationRaw, Router } from "vue-router";

type Click = (e: MouseEvent) => void;
interface LinkProps { to?: RouteLocationRaw; replace?: boolean; ariaCurrentValue?: string; custom?: boolean; external?: boolean; target?: string }

/** A path from the root: `//host`, and what a browser reads as it, is another site. */
const ROOTED = /^\/(?![/\\\t\n\r])/;
const clicks = new WeakMap<Router, { push: Click; replace: Click }>();

const addressOf = (router: Router, link: Element) => link.getAttribute("href")!.slice(router.options.history.base.length);

/** A plain click goes to the page. One with a key or another button is the browser's, and one a handler has prevented before is that handler's: Vue Router's own guard. */
const goes = (router: Router, how: "push" | "replace"): Click => (e) => {
  if (e.metaKey || e.altKey || e.ctrlKey || e.shiftKey || e.button || e.defaultPrevented) return;
  e.preventDefault();
  router[how](addressOf(router, e.currentTarget as Element)).catch(() => {});
};

/** What the `<a>` of a link to a page of the console takes: its address and its click. None for an address that is no page's. A path is written as it stands; a location is told by the router, from the page shown. */
export function pageLink(router: Router, to: RouteLocationRaw | undefined, replace = false): { href: string; onClick: Click } | null {
  if (typeof to === "string" ? !ROOTED.test(to) : !to) return null;
  let click = clicks.get(router);
  if (!click) clicks.set(router, click = { push: goes(router, "push"), replace: goes(router, "replace") });
  return { href: typeof to === "string" ? router.options.history.createHref(to) : router.resolve(to!).href, onClick: replace ? click.replace : click.push };
}

type Page = Pick<RouteLocationResolved, "matched" | "params">;
/** Whether two addresses are one page, as Vue Router says it: the same route with the same params, however each is written (`/library/skills/`, a letter encoded). */
const samePage = (a: Page, b: Page) => a.matched.at(-1) === b.matched.at(-1) && String(Object.entries(a.params)) === String(Object.entries(b.params));

/** The link that draws those to a page of the console itself, and the others by `full`, Nuxt's. */
export function plainLink(full: Component, router: () => Router): FunctionalComponent<LinkProps> {
  const Link: FunctionalComponent<LinkProps> = (props, { slots }) => {
    const { to, replace, ariaCurrentValue, custom, external, target } = props;
    const link = custom || external || target ? null : pageLink(router(), to, replace);
    if (!link) return h(full, { ...props }, slots);
    const current = ariaCurrentValue && samePage(router().resolve(to!), router().currentRoute.value) ? ariaCurrentValue : undefined;
    return h("a", { ...link, "aria-current": current }, slots.default?.());
  };
  Link.props = { to: null as unknown as ObjectConstructor, replace: Boolean, ariaCurrentValue: String, custom: Boolean, external: Boolean, target: String };
  Link.displayName = "NuxtLink";
  return Link;
}

/** Hears a document's events, and calls `then` with a page's address each time the reader comes to a link to it. */
export function pointed(router: Router, then: (to: string) => void): (e: Event) => void {
  let last: Element | null = null;
  return ({ target }) => {
    const link = target instanceof Element ? target.closest("a[href]") : null;
    if (link === last) return;
    last = link;
    const to = link && ROOTED.test(link.getAttribute("href")!) && addressOf(router, link);
    if (to && router.resolve(to).matched.length) then(to);
  };
}
