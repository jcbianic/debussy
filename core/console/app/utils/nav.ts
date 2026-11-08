// La navigation de la coque, sans Vue ni Nuxt : l'entrée qu'une brique donne à la barre latérale, et les miettes qu'une page déclare
// (`definePageMeta({ crumbs })`, résolues par le layout). Testé par `pnpm test`.

/** L'entrée d'une brique dans la barre latérale. `match` : le début des chemins où elle est la page courante. */
export interface NavItem { id: string; to: string; label: string; icon: string; hint?: string; badge?: number; match: string }

/** Une miette déclarée par une page : un libellé fixe, ou la valeur d'un paramètre de la route ; son lien peut nommer un paramètre entre
 * crochets (`/boards/[board]`), remplacé par sa valeur. */
export type CrumbSpec = { label: string; to?: string } | { param: string; to?: string };
/** Une miette affichée. */
export interface Crumb { label: string; to?: string }

type Params = Record<string, string | string[] | undefined>;

/** Les miettes d'une page, les paramètres de la route remplacés par leur valeur. */
export function resolveCrumbs(specs: readonly CrumbSpec[] | undefined, params: Params): Crumb[] {
  const value = (name: string) => [params[name] ?? ""].flat().join("/");
  return (specs ?? []).map((s) => {
    const label = "label" in s ? s.label : value(s.param);
    return s.to ? { label, to: s.to.replace(/\[(\w+)\]/g, (_, name: string) => encodeURIComponent(value(name))) } : { label };
  });
}

/** L'entrée est la page courante sur son chemin et en dessous (à la frontière d'un segment), pas sur un simple préfixe. */
export function isCurrent(item: Pick<NavItem, "match">, path: string): boolean {
  return path === item.match || path.startsWith(item.match.endsWith("/") ? item.match : `${item.match}/`);
}
