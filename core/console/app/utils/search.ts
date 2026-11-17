/** The page's search field (`data-search`) put in reach and focused: a compact header hides it, so the page first goes back to its top, where the
 * header unfolds (its transition is the CSS's), and the focus follows. */
export function focusSearch(): void {
  const field = () => document.querySelector<HTMLElement>("#main [data-search]");
  if (field()?.offsetParent) { field()?.focus(); return; }
  window.scrollTo({ top: 0 });
  window.setTimeout(() => field()?.focus(), 250);
}
