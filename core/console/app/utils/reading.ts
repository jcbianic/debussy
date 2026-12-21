
export type Reading = { at: number; past: boolean; end: boolean };

export function readingAt(reached: readonly boolean[], end: boolean): number {
  if (end) return Math.max(0, reached.length - 1);
  return Math.max(0, reached.lastIndexOf(true));
}
