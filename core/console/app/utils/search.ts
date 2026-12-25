/** The page's search field (`data-search`) put in reach and focused: a compact header hides it, so the page first goes back to its top, where the
 * header unfolds, and the focus follows as soon as the field is there (within two or three frames; given up after `FRAMES`, on a page that has none). */
const FRAMES = 30;

export function focusSearch(): void {
  const focused = () => {
    const field = document.querySelector<HTMLElement>("#main [data-search]");
    if (!field?.offsetParent) return false;
    if (field.closest("[data-tools='']")) window.scrollTo({ top: 0 });   // in a header that turns compact: on a page that has just scrolled it would at the next frame, and hide the field under the words being typed
    field.focus({ preventScroll: true });   // no scroll, which would turn the header compact and hide the field
    return true;
  };
  if (focused()) return;
  window.scrollTo({ top: 0 });
  const next = (left: number) => requestAnimationFrame(() => { if (!focused() && left) next(left - 1); });
  next(FRAMES);
}
