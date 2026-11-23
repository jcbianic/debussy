<script setup lang="ts">
// The text of a file deposited on a card, numbered as the brick numbers it (nothing is counted here), as one view on « units »: each carries
// the lines it takes in the source: a line in the Source view, a block or a list item of the markdown in the Formatted view (`formatted`, drawn
// by BaseMarkdown from `lines.join("\n")`, the same lines the brick counts, never from another text). On a file's form a margin is on the left,
// and the gesture is the diff's: the « + » of a unit opens a field under it; shift-click on a second « + », or a drag that starts on a « + »
// (pressing on the text starts nothing, so selecting and copying stay as they are), marks a range of units; the − and + of the field do it
// on a touch screen. The « + » of each unit is always there, quiet, and stronger when the unit is hovered; a line at the head says the gesture and
// how many of this file's comments wait in the buffer. Every listener is on the list: none on `window`. The comment is emitted (`comment`, `{ line, end_line }`), the buffer is
// the card's. Under a unit: the comments whose last line it holds (the deposit's own, an artifact is immutable, then those queued): both views
// show the same notes. One whose first line is no longer as it was (`anchor`), closes the file, « sur une ancienne version ». A comment on the artifact as a
// whole (`line` 0) is not a line's and is not drawn here; a diff deposited is tinted by what its lines begin with.
import type { CardArtifact, CardFeedbackItem, CardUnit } from "../../utils/cards";
/** A comment on lines, as the page puts it in the card's buffer (it adds the type and the version). */
type SourceComment = Pick<CardFeedbackItem, "artifact" | "line" | "end_line" | "text" | "quote" | "files">;
type Range = { line: number; end_line: number };
const { t } = useI18n();

const props = defineProps<{ form: string; deposit: Pick<CardArtifact, "id" | "name" | "comments">; lines: readonly string[]; queued?: readonly Pick<CardFeedbackItem, "artifact" | "line" | "end_line" | "text" | "files" | "quote">[]; diff?: boolean; formatted?: boolean }>();
const emit = defineEmits<{ comment: [c: SourceComment] }>();
const margin = computed(() => cardLineCommentable(props.form));
const units = computed(() => cardTextUnits(props.lines, !!props.formatted));
const start = ref<CardUnit | null>(null);   // the last « + » pressed: where a shift-click or a drag starts
const range = ref<Range | null>(null);   // the lines marked: the field is open under the unit of the last one, or the drag is on its way
const dragging = ref(false);
let before: Range | null = null;   // what was marked when the drag began, put back if it ends on one unit or is cancelled
const mine = computed(() => (props.queued ?? []).filter((c) => c.artifact === props.deposit.id));
const kind = (text: string) => (!props.diff ? undefined : text.startsWith("@@") ? "hunk" : text.startsWith("+") ? "add" : text.startsWith("-") ? "del" : undefined);
const endOf = (c: { line: number; end_line?: number | null }) => c.end_line || c.line;
const whole = (c: { line: number; end_line?: number | null }) => c.line >= 1 && endOf(c) >= c.line && endOf(c) <= props.lines.length;
/** The sent comments whose first line is still as it was; the others (another text under that number, or none) close the file. */
const live = computed(() => props.deposit.comments.filter((c) => c.line > 0 && props.lines[c.line - 1] === c.anchor && whole(c)));
const old = computed(() => props.deposit.comments.filter((c) => c.line > 0 && !live.value.includes(c)));
const queuedHere = computed(() => mine.value.filter((c) => (c.line ?? 0) > 0 && whole({ line: c.line!, end_line: c.end_line })).map((c) => ({ ...c, line: c.line! })));
const sentAt = computed(() => cardNotesByUnit(units.value, live.value));
const queuedAt = computed(() => cardNotesByUnit(units.value, queuedHere.value));
const lost = computed(() => mine.value.filter((c) => (c.line ?? 0) > 0 && !whole({ line: c.line!, end_line: c.end_line })));
const noted = computed(() => [...live.value, ...queuedHere.value].filter((c) => endOf(c) > c.line));
/** The unit the field is open under, by its first line: the one that holds the range's last line. */
const composerAt = computed(() => (range.value ? units.value[cardUnitAt(units.value, range.value.end_line)]?.from ?? null : null));
const marked = (u: CardUnit) => !!range.value && u.from <= range.value.end_line && u.to >= range.value.line;
const covered = (u: CardUnit) => noted.value.some((c) => u.from <= endOf(c) && u.to >= c.line);
const step = computed(() => ({
  shrink: !!range.value && cardUnitStep(units.value, range.value, -1) !== range.value,
  grow: !!range.value && cardUnitStep(units.value, range.value, 1) !== range.value,
}));
const unitOf = (el: Element | null): CardUnit | null => {
  const at = el?.closest("[data-from]");
  return at ? { from: Number(at.getAttribute("data-from")), to: Number(at.getAttribute("data-to")) } : null;
};
function close() { range.value = null; start.value = null; }
/** A click on a « + »: the field opens under that unit, or closes if it was open on it alone; with shift, the range from the last « + ». */
function ask(u: CardUnit, e: MouseEvent) {
  if (e.shiftKey && start.value) { range.value = cardUnitRange(start.value, u); return; }
  const open = range.value && range.value.line === u.from && range.value.end_line === u.to;
  start.value = u;
  range.value = open ? null : { line: u.from, end_line: u.to };
}
/** A press on a « + » (main button, no shift): a drag begins there. */
function down(u: CardUnit, e: PointerEvent) {
  if (e.button !== 0 || e.shiftKey) return;
  e.preventDefault();
  before = range.value;
  start.value = u;
  range.value = { line: u.from, end_line: u.to };
  dragging.value = true;
}
/** The pointer over a unit: the range goes to it. */
function over(e: Event) {
  if (!dragging.value || !start.value) return;
  const u = unitOf(e.target as Element | null);
  if (u) range.value = cardUnitRange(start.value, u);
}
/** The button up: a range of several units stays and opens its field; one unit is the click's, which comes next. */
function up() {
  if (!dragging.value) return;
  dragging.value = false;
  const u = start.value;
  if (range.value && u && range.value.line === u.from && range.value.end_line === u.to) range.value = before;
  before = null;
}
/** The pointer out of the text, or the press cancelled: what was marked before is put back. */
function leave() {
  if (!dragging.value) return;
  dragging.value = false;
  range.value = before;
  before = null;
}
function add(text: string, files: File[]) {
  const r = range.value;
  if (!r) return;
  emit("comment", { artifact: props.deposit.id, line: r.line, ...(r.end_line > r.line ? { end_line: r.end_line } : {}), quote: props.lines[r.line - 1] ?? "", text, ...(files.length ? { files } : {}) });
  close();
}
const rows = computed(() => units.value.map((u) => ({ u, text: props.lines[u.from - 1] ?? "" })));
const here = (from: number) => ({ sent: sentAt.value.get(from) ?? [], queued: queuedAt.value.get(from) ?? [], open: composerAt.value === from && !dragging.value });
onMounted(() => { if (/^#L\d+$/.test(globalThis.location?.hash ?? "")) document.getElementById(globalThis.location.hash.slice(1))?.scrollIntoView?.({ block: "center" }); });
watch(() => props.deposit.id, () => { close(); dragging.value = false; before = null; });
</script>

<template>
  <section class="source" :class="formatted ? 'source--formatted' : 'mono'" data-test="source" :aria-label="t('card.source.label', { name: deposit.name })" :data-dragging="dragging || undefined" @pointerover="over" @pointerup="up" @pointerleave="leave" @pointercancel="leave">
    <p v-if="margin" class="source__hint" data-test="source-hint">
      <UIcon name="i-lucide-message-square-plus" class="icon-s" />
      <span>{{ formatted ? t("card.source.hintBlocks") : t("card.source.hintLines") }}</span>
      <b v-if="mine.length" class="source__waiting" data-test="source-waiting">{{ t("card.source.waiting", { n: mine.length }, mine.length) }}</b>
    </p>
    <BaseMarkdown v-if="formatted" :text="lines.join('\n')" outlined class="card-doc card-doc--md card-doc--commentable">
      <template v-if="margin" #gutter="u">
        <span class="source__gut" :data-range="marked(u) || undefined" :data-noted="covered(u) || undefined">
          <button type="button" class="card-diff__add source__add" :aria-label="t('card.source.commentLines', { span: cardSpanText({ line: u.from, end_line: u.to }) })" :title="t('card.diff.comment')" data-test="source-add" @pointerdown="down(u, $event)" @click="ask(u, $event)">+</button>
        </span>
      </template>
      <template #after="u">
        <CardArtifactNotes v-if="here(u.from).sent.length || here(u.from).queued.length || here(u.from).open" :name="deposit.name" :sent="here(u.from).sent" :queued="here(u.from).queued" :range="here(u.from).open ? range : null" :can-shrink="step.shrink" :can-grow="step.grow" @add="add" @cancel="close" @step="(by) => (range = cardUnitStep(units, range!, by))" />
      </template>
    </BaseMarkdown>
    <template v-else>
      <template v-for="x in rows" :key="x.u.from">
        <div :id="`L${x.u.from}`" class="source__row" :data-from="x.u.from" :data-to="x.u.to" :data-kind="kind(x.text)" :data-margin="margin || undefined" :data-range="marked(x.u) || undefined" :data-noted="covered(x.u) || undefined" data-test="source-row">
          <span v-if="margin" class="source__gut">
            <button type="button" class="card-diff__add source__add" :aria-label="t('card.diff.commentLine', { line: x.u.from })" :title="t('card.diff.comment')" data-test="source-add" @pointerdown="down(x.u, $event)" @click="ask(x.u, $event)">+</button>
          </span>
          <i class="source__n">{{ x.u.from }}</i><code>{{ x.text || " " }}</code>
        </div>
        <CardArtifactNotes v-if="here(x.u.from).sent.length || here(x.u.from).queued.length || here(x.u.from).open" :name="deposit.name" :sent="here(x.u.from).sent" :queued="here(x.u.from).queued" :range="here(x.u.from).open ? range : null" :can-shrink="step.shrink" :can-grow="step.grow" @add="add" @cancel="close" @step="(by) => (range = cardUnitStep(units, range!, by))" />
      </template>
    </template>
    <div v-if="old.length || lost.length" class="card-notes" data-test="source-old">
      <p v-for="(c, j) in old" :key="`o${j}`" class="card-note" data-test="source-note-old"><small>{{ t("card.diff.oldLine", { line: c.line, anchor: c.anchor }) }}</small>{{ c.text }}</p>
      <p v-for="(c, j) in lost" :key="`l${j}`" class="card-note" data-queued data-test="source-note-lost"><small>{{ t("card.diff.queued") }}</small>{{ c.text }}</p>
    </div>
  </section>
</template>
