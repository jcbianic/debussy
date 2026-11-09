// The shell's navigation, without Vue or Nuxt: the entry a brick gives the sidebar, and the crumbs a page declares
// (`definePageMeta({ crumbs })`, resolved by the layout). Tested by `pnpm test`.

/** A brick's entry in the sidebar. `match`: the start of the paths where it is the current page. */
export interface NavItem { id: string; to: string; label: string; icon: string; hint?: string; badge?: number; match: string }

/** A crumb declared by a page: a fixed label, or the value of a route parameter. */
export type CrumbSpec = { label: string; to?: string } | { param: string; to?: string };
/** A crumb as shown. */
export interface Crumb { label: string; to?: string }

type Params = Record<string, string | string[] | undefined>;

/** A page's crumbs, the route's parameters replaced by their value. */
export function resolveCrumbs(specs: readonly CrumbSpec[] | undefined, params: Params): Crumb[] {
  return (specs ?? []).map((s) => {
    const label = "label" in s ? s.label : [params[s.param] ?? ""].flat().join("/");
    return s.to ? { label, to: s.to } : { label };
  });
}

/** The entry is the current page on its path and below it (at a segment's boundary), not on a mere prefix. */
export function isCurrent(item: Pick<NavItem, "match">, path: string): boolean {
  return path === item.match || path.startsWith(item.match.endsWith("/") ? item.match : `${item.match}/`);
}
