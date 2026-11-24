// How long a change of card moves, read from the token `--sk-move` so that no duration is copied in a script; 0 when no CSS is loaded (a test) or the token is unreadable.
export function moveMs(): number {
  if (typeof document === "undefined") return 0;
  const raw = getComputedStyle(document.documentElement).getPropertyValue("--sk-move").trim();
  const ms = raw.endsWith("ms") ? parseFloat(raw) : raw.endsWith("s") ? parseFloat(raw) * 1000 : NaN;
  return Number.isFinite(ms) ? ms : 0;
}
