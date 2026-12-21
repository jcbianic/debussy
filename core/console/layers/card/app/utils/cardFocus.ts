// The focus alone moves along the tabs; a button's own Enter or click opens.

export function cardRoveFocus(e: KeyboardEvent, [back, forth]: readonly [string, string], within = "[role=tab]") {
  if (e.key !== back && e.key !== forth) return;
  const all = [...(e.currentTarget as HTMLElement).querySelectorAll<HTMLElement>(within)];
  const at = all.indexOf(document.activeElement as HTMLElement);
  e.preventDefault();
  e.stopPropagation();
  all[Math.min(all.length - 1, Math.max(0, at < 0 ? 0 : at + (e.key === forth ? 1 : -1)))]?.focus();
}
