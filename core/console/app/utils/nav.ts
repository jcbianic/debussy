// The shell's navigation, without Vue or Nuxt: the entry a brick gives the sidebar, and the crumbs a page declares
// (`definePageMeta({ crumbs })`, resolved by the layout). Tested by `pnpm test`.

/** A brick's entry in the sidebar. `match`: the start of the paths where it is the current page; `image`: an image in place of the
 * icon (the instance's icon), the icon coming back when it does not load; `tag`: a word on the entry (« dev »), `badge`: a count. */
export interface NavItem { id: string; to: string; label: string; icon: string; image?: string; hint?: string; badge?: number; tag?: string; match: string }

/** The console's brand, at the top of the sidebar: whom it runs for, its logo (null: Debussy's), and the word under the name. */
export interface Brand { name: string; logo: string | null; by: string }

/** A crumb declared by a page: a fixed label, or the value of a route parameter; its link may name a parameter in brackets
 * (`/boards/[board]`), replaced by its value. */
export type CrumbSpec = { label: string; to?: string } | { param: string; to?: string };
/** A crumb as shown. */
export interface Crumb { label: string; to?: string }

type Params = Record<string, string | string[] | undefined>;

/** A page's crumbs, the route's parameters replaced by their value. */
export function resolveCrumbs(specs: readonly CrumbSpec[] | undefined, params: Params): Crumb[] {
  const value = (name: string) => [params[name] ?? ""].flat().join("/");
  return (specs ?? []).map((s) => {
    const label = "label" in s ? s.label : value(s.param);
    return s.to ? { label, to: s.to.replace(/\[(\w+)\]/g, (_, name: string) => encodeURIComponent(value(name))) } : { label };
  });
}

/** The entry is the current page on its path and below it (at a segment's boundary), not on a mere prefix. */
export function isCurrent(item: Pick<NavItem, "match">, path: string): boolean {
  return path === item.match || path.startsWith(item.match.endsWith("/") ? item.match : `${item.match}/`);
}
