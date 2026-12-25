import { computed, onBeforeUnmount } from "vue";

// One frame loop for what a view draws moving (ADR 0104 D1). `step` draws a frame, `dt` ms after the one before (16 for the first, 50 at most: a tab come back does not leap), and says whether something still moves: at rest, no frame is asked for.
// `calm` is the reduced motion, `reduced` when it says, else the system's: nothing starts under it.
export function useFrames(step: (now: number, dt: number) => boolean, o: { reduced?: () => boolean | undefined } = {}) {
  const calm = computed(() => o.reduced?.() ?? (typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches));
  let frame = 0, last = 0;
  const ask = () => { frame ||= requestAnimationFrame(tick); };
  function tick(now: number) {
    frame = 0;
    const dt = Math.min(50, last ? now - last : 16);
    last = now;
    if (step(now, dt)) ask(); else last = 0;
  }
  onBeforeUnmount(() => { if (frame) cancelAnimationFrame(frame); });
  return { kick: () => { if (!calm.value) ask(); }, calm };
}
