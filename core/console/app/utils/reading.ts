// Where a reader is in a long document: the rule shared by every place that marks the section or the hunk being read (the outline of a
// markdown, the hunks of a diff), pure; the observing of the page is `useReading`'s.

/** `at`: the target being read; `past`: its head has gone above the reading line; `end`: the end of the document is on screen. */
export type Reading = { at: number; past: boolean; end: boolean };

/** The target being read: the last one the reading line has reached (`reached[i]`), the first while none has, and the last when the end of the document is on screen. */
export function readingAt(reached: readonly boolean[], end: boolean): number {
  if (end) return Math.max(0, reached.length - 1);
  return Math.max(0, reached.lastIndexOf(true));
}
