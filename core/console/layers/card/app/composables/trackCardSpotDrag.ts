// Named `track…`, not `use…`: a presenter calls it (a `useCard…` call is a brick's composable, which a presenter does not make); it acts on the rows the
// presenter hands it and listens to nothing outside them (none on `window`: the presenter binds `down`, `over`, `up` and `leave` on its own elements).
// The lines a Director marks to comment, in a block of diff rows: the « + » pressed last (`start`), the range marked (`range`, one block of one side: the
// field is open under its last line, or the drag is on its way: `dragging`) and the text of the field (`draft`, kept here because − and + move the field).
// A click or a shift-click is `ask`; a drag begins on a « + » or a line number (`down`), follows the pointer over the rows (`over`, which reads a row by its
// `data-row`, its index in `rows()`; what has none, a fold or a jump, changes nothing), ends at the release (`up`) and is cancelled by leaving (`leave`).
// A range is kept only whole (`cardSpotRange`), so a drag that crosses a hole keeps its last whole one.
export type CardSpot = { line: number; side: "new" | "old" };
export type CardSpotRange = { line: number; end_line: number; side: "new" | "old" };
type Row = { old: number | null; new: number | null };

export function trackCardSpotDrag(rows: () => readonly Row[]) {
  const start = ref<CardSpot | null>(null);   // the last « + » pressed: where a shift-click or a drag starts
  const range = ref<CardSpotRange | null>(null);
  const dragging = ref(false);
  const draft = ref<{ text: string; files: File[] }>({ text: "", files: [] });
  let before: CardSpotRange | null = null;   // what was marked when the drag began, put back if it ends on one line or is cancelled
  const spotOf = (r: Row): CardSpot | null => cardRowSpot(r as never);
  const single = (spot: CardSpot): CardSpotRange => ({ ...spot, end_line: spot.line });

  const keep = (text: string, files: File[]) => { draft.value = { text, files: [...files] }; };
  const can = (by: 1 | -1) => !!range.value && !!cardSpotStep(rows() as never, range.value, by);
  /** The field's − and +: the range's end one line further or nearer, when it stays whole. */
  function step(by: 1 | -1) { const next = range.value && cardSpotStep(rows() as never, range.value, by); if (next) range.value = next; }
  /** The field closes, the range and the text with it. */
  function close() { range.value = null; start.value = null; draft.value = { text: "", files: [] }; }
  /** The drag is over or abandoned, whatever the range: the file or the anchor changed. */
  function stop() { dragging.value = false; before = null; }
  /** A click on a « + »: the field opens under that line, or closes if it was open on it alone; with shift, the range from the last « + » when it is whole. */
  function ask(spot: CardSpot, e: MouseEvent) {
    const more = e.shiftKey && start.value ? cardSpotRange(rows() as never, start.value, spot) : null;
    if (more) { range.value = more; return; }
    const open = range.value && range.value.line === spot.line && range.value.end_line === spot.line && range.value.side === spot.side;
    start.value = spot;
    draft.value = { text: "", files: [] };   // another field, another text
    range.value = open ? null : single(spot);
  }
  /** A press on a « + » or on a line number (main button, no shift): a drag begins there. */
  function down(spot: CardSpot, e: PointerEvent) {
    if (e.button !== 0 || e.shiftKey) return;
    e.preventDefault();
    before = range.value;
    start.value = spot;
    range.value = single(spot);
    dragging.value = true;
  }
  /** The pointer over a row: the range goes to it, if it is whole; else it stays as it was. */
  function over(e: Event) {
    if (!dragging.value || !start.value) return;
    const el = (e.target as Element | null)?.closest("[data-row]");
    const spot = el ? spotOf(rows()[Number(el.getAttribute("data-row"))] ?? { old: null, new: null }) : null;
    const next = spot && cardSpotRange(rows() as never, start.value, spot);
    if (next) range.value = next;
  }
  /** The button up: a range of several lines stays and opens its field; one line is the click's, which comes next. */
  function up() {
    if (!dragging.value) return;
    dragging.value = false;
    if (range.value && range.value.end_line === range.value.line) range.value = before;
    before = null;
  }
  /** The pointer out, or the press cancelled: what was marked before is put back. */
  function leave() {
    if (!dragging.value) return;
    dragging.value = false;
    range.value = before;
    before = null;
  }
  return { start, range, dragging, draft, keep, can, step, close, stop, ask, down, over, up, leave };
}
