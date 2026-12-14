// The keys of a list of tabs (a `tablist`): the arrows move the focus along its tabs and stop at its ends; the focus alone, a button's own Enter or click opens.

/** `back` and `forth` (the names of two keys, `ArrowLeft` and `ArrowRight`, or `ArrowUp` and `ArrowDown`) move the focus to the element of `within` (the tabs by default) before or after the one that holds it, within the list the event is on. They are the list's own keys, not the page's. */
export function cardRoveFocus(e: KeyboardEvent, [back, forth]: readonly [string, string], within = "[role=tab]") {
  if (e.key !== back && e.key !== forth) return;
  const all = [...(e.currentTarget as HTMLElement).querySelectorAll<HTMLElement>(within)];
  const at = all.indexOf(document.activeElement as HTMLElement);
  e.preventDefault();
  e.stopPropagation();
  all[Math.min(all.length - 1, Math.max(0, at < 0 ? 0 : at + (e.key === forth ? 1 : -1)))]?.focus();
}
