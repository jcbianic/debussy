<script setup lang="ts">
// The diff of the open file, alone: its path and its lines added and removed above, then its numbered rows, tinted (the numbers on
// each side are the brick's: nothing is counted here). A file cut short says so. The margin's « + » of a row opens a field under it;
// the comment is emitted (`comment`), the queue is the handler's. A comment is on a line or on a range of lines of one side: a
// shift-click on a second « + » of the same side, or a drag that starts on a « + » (and on nothing else: pressing on the code or the
// numbers starts nothing, so selecting and copying text stay as they are) and goes over the rows. `cardSpotRange` says which ranges
// are whole; a drag that crosses a hole keeps its last whole one; leaving the diff cancels it. Every listener is on the list: none on `window`.
// Under the last row of a comment: those already sent, then those queued. The sent comments whose lines are no longer as they were
// (`outdated`, or a range no longer whole), and the queued ones with no rows, close the file. The head carries the file's « seen » mark; the foot of a file
// not seen marks it and goes to the next unseen one (`act`), naming it. The head sticks under the page's: it says the hunk being read and the file's rank
// in the order shown (`rank`; its `at` is −1 when the filter hides the file). The hunk being read is the one whose head reached the line under the sticky
// head (`useReading`, no listener on `window`), lit in the margin and told to the reading (`act`, `{ here }`), which `J` and `K` start from; `focus` is what
// they ask in return: a row of the file to bring under the head (null: the file's top), each time its `seq` changes; its `flash`, the lines of a comment reached, are lit with the notes on them (`data-flash`, an animation that plays once, played again at each `seq`).
import type { CardDiffAct, CardDiffFocus } from "../../utils/cardDiffMove";
import { cardSamePull, type CardChange, type CardReviewComment } from "../../utils/cards.ts";
const { shortTime } = useFormat();
const { t } = useI18n();

const SEEN_KEY = "v";   // the card's `card.diff.seen`, shown on the button
type Spot = { line: number; side: "new" | "old" };
type Range = { line: number; end_line: number; side: "new" | "old" };
const props = defineProps<{ file: CardChange; queued?: readonly CardReviewComment[]; seen?: boolean; next?: CardChange | null; rank?: { at: number; of: number }; focus?: CardDiffFocus | null }>();
const emit = defineEmits<{ comment: [c: CardReviewComment]; act: [a: CardDiffAct] }>();
const start = ref<Spot | null>(null);   // the last « + » pressed: where a shift-click or a drag starts
const range = ref<Range | null>(null);   // the lines marked: the field is open under the last one, or the drag is on its way
const dragging = ref(false);
const draft = ref("");
const attached = ref<File[]>([]);   // what goes with the comment being written
let before: Range | null = null;   // what was marked when the drag began, put back if it ends on one line or is cancelled
const spotOf = (r: { old: number | null; new: number | null }): Spot | null => cardRowSpot(r as never);
const covers = (c: { line: number; end_line?: number | null; side: string }) => (s: Spot | null) => !!s && s.side === c.side && s.line >= c.line && s.line <= (c.end_line ?? c.line);
const endOf = (c: { line: number; end_line?: number | null; side: string }): Spot => ({ line: c.end_line ?? c.line, side: c.side as "new" | "old" });
const whole = (c: { line: number; end_line?: number | null; side: string }) => !!cardSpotRange(props.file.rows, c, endOf(c));
const many = (c: { line: number; end_line?: number | null }) => !!c.end_line && c.end_line > c.line;
const mine = computed(() => (props.queued ?? []).filter((c) => c.path === props.file.path && cardSamePull(c, props.file)));
const rows = computed(() => { let heads = -1; return props.file.rows.map((r, i) => {   // `heads`: the hunks met so far, to number them
  if (r.kind === "hunk") heads++;
  const spot = spotOf(r);
  const ends = (c: { line: number; end_line?: number | null; side: string }) => !!spot && cardSpotKey(endOf(c)) === cardSpotKey(spot);
  const sent = props.file.comments.filter((c) => !c.outdated && whole(c));
  const queued = mine.value.filter(whole);
  return {
    r, i, spot, hunk: r.kind === "hunk" ? heads : -1,
    marked: !!range.value && covers(range.value)(spot),
    flash: !!lit.value && covers(lit.value)(spot),
    noted: [...sent, ...queued].some((c) => many(c) && covers(c)(spot)),
    last: !!range.value && !!spot && cardSpotKey(endOf(range.value)) === cardSpotKey(spot),
    sent: sent.filter(ends), queued: queued.filter(ends),
  };
}); });
/** The lines a comment was reached on, when the focus is for this file. */
const lit = computed(() => (props.focus && props.focus.path === props.file.path ? props.focus.flash : null));
const flashed = (c: { line: number; end_line?: number | null; side: string }) => !!lit.value && c.side === lit.value.side && c.line === lit.value.line && (c.end_line ?? c.line) === lit.value.end_line;
/** Every row cut into tokens by its language, read once per file: not with `rows`, which a drag recomputes at each move of the pointer. */
const tokens = computed(() => cardDiffTokens(props.file.rows, props.file.path));
const hunks = computed(() => props.file.rows.filter((r) => r.kind === "hunk").length);
const lost = computed(() => mine.value.filter((c) => !whole(c)));
const old = computed(() => props.file.comments.filter((c) => c.outdated || !whole(c)));
const label = computed(() => (range.value ? `${props.file.path}:${cardSpanText(range.value, "-")}` : props.file.path));
const lines = (c: { line: number; end_line?: number | null }) => (many(c) ? t("card.diff.manyLines", { span: cardSpanText(c) }) : t("card.diff.oneLine", { line: c.line }));
const root = ref<HTMLElement | null>(null);
const bar = ref<HTMLElement | null>(null);
/** The line under the page's header and this head, where a hunk's head is when it is being read. */
const line = () => (parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0) + (bar.value?.offsetHeight ?? 0);
const reading = useReading(
  () => (rows.value, root.value ? [...root.value.querySelectorAll("[data-kind=hunk]")] : []),
  { line, end: () => root.value?.querySelector(".card-diff__foot, .card-diff__cut") ?? root.value?.querySelector(".diff--rows")?.lastElementChild },
);
watch(() => `${reading.value.at}|${reading.value.past}|${reading.value.end}`, () => emit("act", { here: { hunk: reading.value.at, past: reading.value.past, end: reading.value.end } }));
/** What the reading asked for, once the file it is for is drawn: a row under the head, smoothly within the file, or the file's top when it is above the line. */
watch(() => props.focus?.seq, async () => {
  const f = props.focus;
  if (!f || f.path !== props.file.path || !root.value) return;
  for (const on of root.value.querySelectorAll("[data-flash]")) { on.removeAttribute("data-flash"); void (on as HTMLElement).offsetWidth; on.setAttribute("data-flash", ""); }   // the same lines again: the animation plays again
  const el = f.row === null ? root.value : root.value.querySelector(`[data-row="${f.row}"]`);
  if (!el || (f.row === null && el.getBoundingClientRect().top >= line())) return;
  el.scrollIntoView({ block: "start", behavior: f.row !== null && !f.flash && !globalThis.matchMedia?.("(prefers-reduced-motion: reduce)").matches ? "smooth" : "instant" });
}, { flush: "post" });
function single(spot: Spot): Range { return { ...spot, end_line: spot.line }; }
function close() { range.value = null; start.value = null; draft.value = ""; }
/** A click on a « + »: the field opens under that line, or closes if it was open on it alone; with shift, the range from the last « + » when it is whole. */
function ask(spot: Spot, e: MouseEvent) {
  const more = e.shiftKey && start.value ? cardSpotRange(props.file.rows, start.value, spot) : null;
  if (more) { range.value = more; return; }
  const open = range.value && range.value.line === spot.line && range.value.end_line === spot.line && range.value.side === spot.side;
  start.value = spot;
  range.value = open ? null : single(spot);
  draft.value = "";
  attached.value = [];
}
/** A press on a « + » (main button, no shift): a drag begins there. */
function down(spot: Spot, e: PointerEvent) {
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
  const spot = el ? spotOf(props.file.rows[Number(el.getAttribute("data-row"))] ?? { old: null, new: null }) : null;
  const next = spot && cardSpotRange(props.file.rows, start.value, spot);
  if (next) range.value = next;
}
/** The button up in the diff: a range of several lines stays and opens its field; one line is the click's, which comes next. */
function up() {
  if (!dragging.value) return;
  dragging.value = false;
  if (range.value && range.value.end_line === range.value.line) range.value = before;
  before = null;
}
/** The pointer out of the diff, or the press cancelled: what was marked before is put back. */
function leave() {
  if (!dragging.value) return;
  dragging.value = false;
  range.value = before;
  before = null;
}
function add() {
  const text = draft.value.trim();
  const r = range.value;
  if (!text || !r) return;
  emit("comment", { path: props.file.path, line: r.line, ...(r.end_line > r.line ? { end_line: r.end_line } : {}), side: r.side, text, ...(props.file.pull ? { pull: props.file.pull } : {}), ...(attached.value.length ? { files: attached.value } : {}) });
  close();
}
watch(() => [props.file.path, props.file.pull], () => { close(); dragging.value = false; before = null; });
</script>

<template>
  <section ref="root" class="card-diff" data-test="card-diff">
    <header ref="bar" class="card-diff__head" data-test="card-diff-head">
      <button type="button" class="card-read" role="checkbox" :aria-checked="!!seen" :title="seen ? t('card.changes.seenUnmark', { name: cardFileName(file.path).name }) : t('card.changes.seenMark', { name: cardFileName(file.path).name })" :aria-label="t('card.changes.seen') + ' : ' + cardFileName(file.path).name" data-test="card-diff-seen" @click="emit('act', { seen: file.path, on: !seen })">
        <UIcon :name="seen ? 'i-lucide-circle-check' : 'i-lucide-circle'" aria-hidden="true" />
      </button>
      <b class="mono">{{ file.path }}</b>
      <span class="num"><i class="card-add">+{{ file.added }}</i> <i class="card-del">−{{ file.removed }}</i></span>
      <span class="card-diff__hunk num" :title="t('card.diff.hunkHint')" data-test="card-diff-hunk">{{ t("card.diff.hunk", { at: hunks ? reading.at + 1 : "–", of: hunks || "–" }) }}</span>
      <span v-if="rank" class="card-diff__rank num" :title="t('card.diff.rankHint')" data-test="card-diff-rank">{{ t("card.diff.rank", { at: rank.at < 0 ? "–" : rank.at + 1, of: rank.of }) }}</span>
    </header>
    <div class="diff diff--rows mono" :data-dragging="dragging || undefined" @pointerover="over" @pointerup="up" @pointerleave="leave" @pointercancel="leave">
      <template v-for="(x, i) in rows" :key="i">
        <div :data-kind="x.r.kind" :data-row="x.i" :data-range="x.marked || undefined" :data-noted="x.noted || undefined" :data-flash="x.flash || undefined" :data-current="(x.hunk >= 0 && x.hunk === reading.at) || undefined" data-test="card-row">
          <span class="diff__gut">
            <button v-if="x.spot" type="button" class="card-diff__add" :aria-label="t('card.diff.commentLine', { line: x.spot.line })" :title="t('card.diff.comment')" data-test="card-comment-add" @pointerdown="down(x.spot, $event)" @click="ask(x.spot, $event)">+</button>
          </span>
          <i class="diff__n" data-side="old">{{ x.r.old ?? "" }}</i><i class="diff__n" data-side="new">{{ x.r.new ?? "" }}</i><code><BaseTokens v-if="x.r.text" :tokens="tokens[x.i]!" /><template v-else>{{ " " }}</template></code>
        </div>
        <div v-if="x.sent.length || x.queued.length || (x.last && range && !dragging)" class="card-notes" data-test="card-notes">
          <p v-for="(c, j) in x.sent" :key="`s${j}`" class="card-note" :data-flash="flashed(c) || undefined" data-test="card-note-sent"><small>{{ t("card.diff.sent", { who: c.actor_name, at: shortTime(c.at) }) }}<template v-if="many(c)"> · {{ lines(c) }}</template></small>{{ c.text }}</p>
          <p v-for="(c, j) in x.queued" :key="`q${j}`" class="card-note" data-queued :data-flash="flashed(c) || undefined" data-test="card-note-queued"><small>{{ t("card.diff.queued") }}<template v-if="many(c)"> · {{ lines(c) }}</template></small>{{ c.text }}<small v-if="c.files?.length" data-test="card-note-files"> · {{ c.files.map((f) => f.name).join(", ") }}</small></p>
          <form v-if="x.last && range && !dragging" class="card-composer" data-test="card-composer" @submit.prevent="add">
            <BaseComposer v-model="draft" v-model:files="attached" surface="review-line" mode="form" :aria-label="t('card.diff.yourCommentOn', { label })" :placeholder="range.end_line > range.line ? t('card.diff.placeholderRange') : t('card.diff.placeholder')" autofocus @keydown.esc="close" @submit="add" />
            <div class="card-composer__row">
              <button type="submit" class="card-composer__go" :disabled="!draft.trim()" data-test="card-comment-queue">{{ t("card.diff.enqueue") }}</button>
              <button type="button" @click="close">{{ t("card.cancel") }}</button>
              <small>{{ t("card.diff.hint") }}</small>
            </div>
          </form>
        </div>
      </template>
      <div v-if="old.length || lost.length" class="card-notes" data-test="card-notes-old">
        <p v-for="(c, j) in old" :key="`o${j}`" class="card-note" data-test="card-note-old"><small><i18n-t keypath="card.diff.old" tag="span"><template #lines>{{ lines(c) }}</template><template #anchor><code class="card-note__anchor">{{ c.anchor }}</code></template></i18n-t></small>{{ c.text }}</p>
        <p v-for="(c, j) in lost" :key="`l${j}`" class="card-note" data-queued data-test="card-note-lost"><small>{{ t("card.diff.lost", { lines: lines(c) }, many(c) ? 2 : 1) }}</small>{{ c.text }}</p>
      </div>
    </div>
    <p v-if="file.truncated" class="card-diff__cut" data-test="card-diff-cut">{{ t("card.diff.cut") }}</p>
    <footer v-if="!seen" class="card-diff__foot" data-test="card-diff-foot">
      <button type="button" class="card-diff__next" data-test="card-diff-next" @click="emit('act', { move: { unseen: true } })"><UIcon name="i-lucide-circle-check" aria-hidden="true" />{{ next ? t("card.changes.seenNext") : t("card.changes.seen") }} <kbd aria-hidden="true">{{ SEEN_KEY }}</kbd></button>
      <span v-if="next" class="card-diff__after"><b class="mono">{{ cardFileName(next.path).name }}</b> <span class="num"><i class="card-add">+{{ next.added }}</i> <i class="card-del">−{{ next.removed }}</i></span></span>
    </footer>
  </section>
</template>
