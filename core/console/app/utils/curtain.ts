// The curtain drawn when the console cannot reach its server: a pixel-art moonlit lake, over the whole window. Pure and without
// auto-imports (nuxt.config.ts reads it, to draw the curtain before any script runs). The scene is the file
// assets/brand/clair-de-lune.svg.txt, written by scripts/curtain/ (a series of <svg>, whose classes and properties are the vocabulary
// assets/css/components/curtain.css colours, scales and moves). `curtainHtml` makes the whole curtain in one string. Tested by `pnpm test`.

const escape = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

/** The whole curtain: the scene (hidden from assistive technology) and the cartouche: the word, drawn on the scene's own grid, the status
 *  (what is going on: a restart, a cold start) and the slow line, both in the reader's words (`words`). */
export function curtainHtml(scene: string, words: { status: string; slow: string }): string {
  return [
    '<div class="curtain" data-test="curtain">',
    `<div class="curtain__world" aria-hidden="true">${scene}</div>`,
    '<div class="curtain__cartouche">',
    '<svg class="curtain__word" viewBox="0 0 34 8" aria-hidden="true"><use href="#curtain-word"/></svg>',
    `<p class="curtain__status" role="status">${escape(words.status)}</p>`,
    `<p class="curtain__slow">${escape(words.slow)}</p>`,
    "</div>",
    "</div>",
  ].join("");
}

/** The scene drawn by Vue takes over from the cold-start template's: its animations take the oldest `startTime` the template's had
 *  (none started: nothing changes), so that the moon does not start again. Pure: it is given the animations, it reads no global. */
export function carryAnimations(from: { startTime: number | null }[], to: { startTime: Animation["startTime"] }[]): void {
  const started = from.map((a) => a.startTime).filter((t): t is number => t !== null);
  if (!started.length) return;
  const oldest = Math.min(...started);
  for (const a of to) a.startTime = oldest;
}
