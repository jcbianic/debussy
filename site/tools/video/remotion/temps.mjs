// The film's clock, shared by the composition (Film.jsx) and the render (lib/rendre.mjs, for the captions' cues): plain JS, no JSX.
export const FPS = 30;

export const MAX_ZOOM = 1.6;

/** The camera that frames `focus` (CSS pixels of the capture): its zoom (1 to MAX_ZOOM, the stills are taken at scale 2) and the corner
 * of the capture at the film's top left, kept inside the capture. A focus keeps its own fields so that the next step can keep it. */
export function frame(focus, W, H) {
  if (focus.zoom) return focus;
  const zoom = Math.min(MAX_ZOOM, Math.max(1, Math.min(W / focus.w, H / focus.h)));
  const cx = focus.x + focus.w / 2, cy = focus.y + focus.h / 2;
  const x = Math.min(W - W / zoom, Math.max(0, cx - W / zoom / 2)), y = Math.min(H - H / zoom, Math.max(0, cy - H / zoom / 2));
  return { ...focus, zoom, ox: x, oy: y };
}

/** The timeline flattened: each still with its first frame, its length, its plan and where the cursor starts from. */
export function layout(timeline) {
  const steps = [];
  let at = 0, from = { x: 760, y: 560 };
  const { width: W, height: H } = timeline.viewport;
  let cam = null;
  timeline.plans.forEach((p, pi) => p.steps.forEach((s, si) => {
    const length = Math.round(s.hold * FPS);
    const before = si === 0 ? null : cam;
    cam = frame(s.focus ?? (si === 0 ? null : before) ?? { x: 0, y: 0, w: W, h: H }, W, H);
    steps.push({ ...s, plan: pi, first: si === 0, at, length, from, cursor: p.steps.some((x) => x.to), cam, before: before ?? cam });
    if (s.to) from = s.to;
    at += length;
  }));
  return { steps, total: at };
}

/** Where each plan starts and ends, in seconds: the captions' cues and the page's chapters. */
export function planTimes(timeline) {
  const { steps, total } = layout(timeline);
  return timeline.plans.map((_, i) => {
    const mine = steps.filter((s) => s.plan === i);
    const next = steps.find((s) => s.plan === i + 1);
    return { start: mine[0].at / FPS, end: (next ? next.at : total) / FPS };
  });
}
