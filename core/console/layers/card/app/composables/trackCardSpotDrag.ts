// Named `track…`, not `use…`: a presenter calls it, and a `useCard…` call is a brick's composable, which a presenter does not make. It listens to nothing outside the rows the presenter hands it (none on `window`).
// A range is kept only whole (`cardSpotRange`), so a drag that crosses a hole keeps its last whole one.
export type CardSpot = { line: number; side: "new" | "old" };
export type CardSpotRange = { line: number; end_line: number; side: "new" | "old" };
type Row = { old: number | null; new: number | null };

export function trackCardSpotDrag(rows: () => readonly Row[]) {
  const start = ref<CardSpot | null>(null);
  const range = ref<CardSpotRange | null>(null);
  const dragging = ref(false);
  const draft = ref<{ text: string; files: File[] }>({ text: "", files: [] });
  let before: CardSpotRange | null = null;
  const spotOf = (r: Row): CardSpot | null => cardRowSpot(r as never);
  const single = (spot: CardSpot): CardSpotRange => ({ ...spot, end_line: spot.line });

  const keep = (text: string, files: File[]) => { draft.value = { text, files: [...files] }; };
  const can = (by: 1 | -1) => !!range.value && !!cardSpotStep(rows() as never, range.value, by);
  function step(by: 1 | -1) { const next = range.value && cardSpotStep(rows() as never, range.value, by); if (next) range.value = next; }
  function close() { range.value = null; start.value = null; draft.value = { text: "", files: [] }; }
  function stop() { dragging.value = false; before = null; }
  function ask(spot: CardSpot, e: MouseEvent) {
    const more = e.shiftKey && start.value ? cardSpotRange(rows() as never, start.value, spot) : null;
    if (more) { range.value = more; return; }
    const open = range.value && range.value.line === spot.line && range.value.end_line === spot.line && range.value.side === spot.side;
    start.value = spot;
    draft.value = { text: "", files: [] };
    range.value = open ? null : single(spot);
  }
  function down(spot: CardSpot, e: PointerEvent) {
    if (e.button !== 0 || e.shiftKey) return;
    e.preventDefault();
    before = range.value;
    start.value = spot;
    range.value = single(spot);
    dragging.value = true;
  }
  function over(e: Event) {
    if (!dragging.value || !start.value) return;
    const el = (e.target as Element | null)?.closest("[data-row]");
    const spot = el ? spotOf(rows()[Number(el.getAttribute("data-row"))] ?? { old: null, new: null }) : null;
    const next = spot && cardSpotRange(rows() as never, start.value, spot);
    if (next) range.value = next;
  }
  function up() {
    if (!dragging.value) return;
    dragging.value = false;
    if (range.value && range.value.end_line === range.value.line) range.value = before;
    before = null;
  }
  function leave() {
    if (!dragging.value) return;
    dragging.value = false;
    range.value = before;
    before = null;
  }
  return { start, range, dragging, draft, keep, can, step, close, stop, ask, down, over, up, leave };
}
