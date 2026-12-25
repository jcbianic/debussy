// How what the console draws moves, shared by the views that glide and send sparks (ADR 0104 D1). Pure: the frame loop is `useFrames`.
export const easeOut = (t: number) => 1 - (1 - t) ** 3;

/** How long a spark flies, in ms. */
export const SPARK_MS = 650;
/** The two waves where it lands: how late each starts, in parts of a wave's life. */
export const WAVE_DELAYS = [0, 0.28] as const;

/** One step of a pose towards its target, `k` of the way left (1: at once); `busy` while a value has not landed. */
export function glideStep(cur: Record<string, number>, target: Record<string, number>, k: number): { next: Record<string, number>; busy: boolean } {
  let busy = false;
  const next = Object.fromEntries(Object.entries(target).map(([p, goal]) => {
    const from = cur[p] ?? goal, d = goal - from;
    if (k >= 1 || Math.abs(d) <= 0.3) return [p, goal];
    busy = true;
    return [p, from + d * k];
  }));
  return { next, busy };
}
