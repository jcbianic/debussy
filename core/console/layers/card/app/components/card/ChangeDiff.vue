<script setup lang="ts">
// The diff of the open file, alone: its path and its lines added and removed above, then its numbered rows, tinted (the numbers on
// each side are the brick's: nothing is counted here). A file cut short says so. The margin's « + » of a row opens a field under it;
// the comment is emitted (`comment`), the queue is the handler's. A comment is on a line or on a range of lines of one side: a
// shift-click on a second « + » of the same side, or a drag that starts on a « + » or on a line number (and on nothing else: pressing on the
// code starts nothing, so selecting and copying text stay as they are) and goes over the rows. A range is one block (`data-range`: first, inside, last
// or only, by `cardRangeEdges`; the rows of the other side caught between its ends are in it) and the field's − and + lengthen or shorten it (`cardSpotStep`). `cardSpotRange` says which ranges
// are whole; a drag that crosses a hole keeps its last whole one; leaving the diff cancels it. Every listener is on the list: none on `window`.
// A comment on the whole file (`line` 0, `cardReviewOnFile`) has the head's button « Commenter le fichier » (a badge counts the file's notes) and a band
// under the head, never in it (`line` reads the head's height): its notes, then its field (focused as it opens, announced by the band's `aria-live`, closed by Échap).
// Under the last row of a comment, `CardChangeNotes`: those already sent, then those queued (reworded or deleted in place: `amend`, `discard`), then the field. The sent comments whose lines are no longer as they were
// (`outdated`, or a range no longer whole), and the queued ones with no rows, close the file. The head carries the file's « seen » mark; the foot of a file
// not seen marks it and goes to the next unseen one (`act`), naming it. The head sticks under the page's: it says the hunk being read and the file's rank
// in the order shown (`rank`; its `at` is −1 when the filter hides the file). The hunk being read is the one whose head reached the line under the sticky
// head (`useReading`, no listener on `window`), lit in the margin and told to the reading (`act`, `{ here }`), which `J` and `K` start from; `focus` is what
// they ask in return: a row of the file to bring under the head (null: the file's top), each time its `seq` changes; its `flash`, the lines of a comment reached, are lit with the notes on them (`data-flash`, an animation that plays once, played again at each `seq`).
import type { CardDiffAct, CardDiffFocus } from "../../utils/cardDiffMove";
import { cardSamePull, type CardChange, type CardReviewComment } from "../../utils/cards.ts";
const { t } = useI18n();

const SEEN_KEY = "v";   // the card's `card.diff.seen`, shown on the button
type Spot = { line: number; side: "new" | "old" };
type Range = { line: number; end_line: number; side: "new" | "old" };
const props = defineProps<{ file: CardChange; queued?: readonly CardReviewComment[]; seen?: boolean; next?: CardChange | null; rank?: { at: number; of: number }; focus?: CardDiffFocus | null }>();
const emit = defineEmits<{ comment: [c: CardReviewComment]; act: [a: CardDiffAct]; amend: [index: number, text: string, files: File[]]; discard: [index: number] }>();
const start = ref<Spot | null>(null);   // the last « + » pressed: where a shift-click or a drag starts
const range = ref<Range | null>(null);   // the lines marked: the field is open under the last one, or the drag is on its way
const dragging = ref(false);
const draft = ref<{ text: string; files: File[] }>({ text: "", files: [] });   // what the field of the range holds: it moves with − and +, so the text is kept here
const keep = (text: string, files: File[]) => { draft.value = { text, files: [...files] }; };
const filing = ref(false);   // the field of the whole file is open
let before: Range | null = null;   // what was marked when the drag began, put back if it ends on one line or is cancelled
const spotOf = (r: { old: number | null; new: number | null }): Spot | null => cardRowSpot(r as never);
const covers = (c: { line: number; end_line?: number | null; side: string }) => (s: Spot | null) => !!s && s.side === c.side && s.line >= c.line && s.line <= (c.end_line ?? c.line);
const endOf = (c: { line: number; end_line?: number | null; side: string }): Spot => ({ line: c.end_line ?? c.line, side: c.side as "new" | "old" });
const whole = (c: { line: number; end_line?: number | null; side: string }) => !!cardSpotRange(props.file.rows, c, endOf(c));
const many = (c: { line: number; end_line?: number | null }) => !!c.end_line && c.end_line > c.line;
const mine = computed(() => (props.queued ?? []).flatMap((c, index) => (c.path === props.file.path && cardSamePull(c, props.file) ? [{ ...c, index }] : [])));   // `index`: its place in the whole queue, which `amend` and `discard` name
const onFile = computed(() => props.file.comments.filter(cardReviewOnFile));   // sent on the whole file: they never go with the lines, nor into the old ones
const queuedOnFile = computed(() => mine.value.filter(cardReviewOnFile));
const director = directorVoice(null);
const edgesOf = (cs: readonly { line: number; end_line?: number | null; side: string }[]) => {   // each row's place in the blocks of `cs`, the first block to name it winning
  const per = cs.map((c) => cardRangeEdges(props.file.rows, { line: c.line, end_line: c.end_line ?? c.line, side: c.side }));
  return props.file.rows.map((_, i) => per.map((e) => e[i]).find((e) => e) ?? null);
};
const rows = computed(() => { let heads = -1; const mark = range.value && edgesOf([range.value]); const notes = edgesOf([...props.file.comments.filter((c) => !c.outdated && whole(c)), ...mine.value.filter(whole)].filter(many)); return props.file.rows.map((r, i) => {   // `heads`: the hunks met so far, to number them
  if (r.kind === "hunk") heads++;
  const spot = spotOf(r);
  const ends = (c: { line: number; end_line?: number | null; side: string }) => !!spot && cardSpotKey(endOf(c)) === cardSpotKey(spot);
  const sent = props.file.comments.filter((c) => !c.outdated && whole(c));
  const queued = mine.value.filter(whole);
  return {
    r, i, spot, hunk: r.kind === "hunk" ? heads : -1,
    marked: mark?.[i] ?? null,
    flash: !!lit.value && covers(lit.value)(spot),
    noted: notes[i]!,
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
const lost = computed(() => mine.value.filter((c) => !cardReviewOnFile(c) && !whole(c)));
const can = (by: 1 | -1) => !!range.value && !!cardSpotStep(props.file.rows, range.value, by);
const old = computed(() => props.file.comments.filter((c) => !cardReviewOnFile(c) && (c.outdated || !whole(c))));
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
function close() { range.value = null; start.value = null; draft.value = { text: "", files: [] }; }
/** The head's button: the field of the whole file opens, or closes. */
function toggleFile() { filing.value = !filing.value; }
function addFile(text: string, files: File[]) {
  if (!text) return;
  emit("comment", { path: props.file.path, line: 0, side: "new", text, ...(files.length ? { files } : {}) });
  filing.value = false;
}
/** The field's − and +: the range's end one line further or nearer, when it stays whole. */
function step(by: 1 | -1) { const next = range.value && cardSpotStep(props.file.rows, range.value, by); if (next) range.value = next; }
/** A click on a « + »: the field opens under that line, or closes if it was open on it alone; with shift, the range from the last « + » when it is whole. */
function ask(spot: Spot, e: MouseEvent) {
  const more = e.shiftKey && start.value ? cardSpotRange(props.file.rows, start.value, spot) : null;
  if (more) { range.value = more; return; }
  const open = range.value && range.value.line === spot.line && range.value.end_line === spot.line && range.value.side === spot.side;
  start.value = spot;
  draft.value = { text: "", files: [] };   // another field, another text
  range.value = open ? null : single(spot);
}
/** A press on a « + » or on a line number (main button, no shift): a drag begins there. */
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
function add(text: string, files: File[]) {
  const r = range.value;
  if (!text || !r) return;
  emit("comment", { path: props.file.path, line: r.line, ...(r.end_line > r.line ? { end_line: r.end_line } : {}), side: r.side, text, ...(props.file.pull ? { pull: props.file.pull } : {}), ...(files.length ? { files } : {}) });
  close();
}
watch(() => [props.file.path, props.file.pull], () => { close(); filing.value = false; dragging.value = false; before = null; });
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
      <button type="button" class="card-diff__file" :aria-label="t('card.diff.commentFile')" :aria-expanded="filing" :title="t('card.diff.commentFile')" data-test="card-file-comment" @click="toggleFile">
        <UIcon name="i-lucide-message-square" aria-hidden="true" /><span>{{ t("card.diff.commentFile") }}</span>
        <b v-if="onFile.length + queuedOnFile.length" class="num" :title="t('card.diff.commentFileCount', { n: onFile.length + queuedOnFile.length }, onFile.length + queuedOnFile.length)" data-test="card-file-count">{{ onFile.length + queuedOnFile.length }}</b>
      </button>
    </header>
    <div v-if="filing || onFile.length || queuedOnFile.length" class="card-diff__band" role="group" :aria-label="t('card.diff.fileNotes')" aria-live="polite" data-test="card-file-notes">
      <CardChangeNotes :path="file.path" :who="director" :sent="onFile" :queued="queuedOnFile" :file="filing" @add="addFile" @cancel="filing = false" @amend="(i, text, files) => emit('amend', i, text, files ?? queued?.[i]?.files ?? [])" @discard="(i) => emit('discard', i)" />
    </div>
    <div class="diff diff--rows mono" :data-dragging="dragging || undefined" @pointerover="over" @pointerup="up" @pointerleave="leave" @pointercancel="leave">
      <template v-for="(x, i) in rows" :key="i">
        <div :data-kind="x.r.kind" :data-row="x.i" :data-range="x.marked ?? undefined" :data-noted="x.noted ?? undefined" :data-flash="x.flash || undefined" :data-current="(x.hunk >= 0 && x.hunk === reading.at) || undefined" data-test="card-row">
          <span class="diff__gut">
            <button v-if="x.spot" type="button" class="card-diff__add" :aria-label="t('card.diff.commentLine', { line: x.spot.line })" :title="t('card.diff.comment')" data-test="card-comment-add" @pointerdown="down(x.spot, $event)" @click="ask(x.spot, $event)">+</button>
          </span>
          <i class="diff__n" data-side="old" data-test="card-row-old" @pointerdown="x.spot && down(x.spot, $event)">{{ x.r.old ?? "" }}</i><i class="diff__n" data-side="new" data-test="card-row-new" @pointerdown="x.spot && down(x.spot, $event)">{{ x.r.new ?? "" }}</i><code><BaseTokens v-if="x.r.text" :tokens="tokens[x.i]!" /><template v-else>{{ " " }}</template></code>
        </div>
        <CardChangeNotes
          v-if="x.sent.length || x.queued.length || (x.last && range && !dragging)" :path="file.path" :who="director" :sent="x.sent" :queued="x.queued" :range="x.last && !dragging ? range : null"
          :can-shrink="can(-1)" :can-grow="can(1)" :draft="x.last && !dragging ? draft : undefined" :flashed="flashed" @keep="keep" @add="add" @cancel="close" @step="step" @amend="(i, text, files) => emit('amend', i, text, files ?? queued?.[i]?.files ?? [])" @discard="(i) => emit('discard', i)"
        />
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
