<script setup lang="ts">
// The text of a file deposited on a card, numbered as the brick numbers it (nothing is counted here), drawn as a code review draws a file: a head
// with its name, then a table of « units », each carrying the lines it takes in the source: a line in the Source view, a block or a list item of
// the markdown in the Formatted view (`formatted`, drawn by BaseMarkdown from `lines.join("\n")`, the same lines the brick counts, never from
// another text). On a file's form, the gestures are a code review's: hovering a unit shows a blue « + » on its number (on its margin when
// formatted); a click on it opens the comment field in line, under it. A click on a number marks that unit, shift-click on a second number or
// « + » marks the range from it, a drag from a number or a « + » marks the units it passes over (pressing on the text starts nothing, so selecting
// and copying stay as they are); the marked units are tinted, and a « + » clicked inside them opens the field on all of them; the − and + of the
// field do it on a touch screen, where the « + » is always shown. Every listener is on the table: none on `window`. The comment is emitted
// (`comment`, `{ line, end_line }`), the buffer is the card's. Under a unit: the threads whose last line it holds (the deposit's own, an
// artifact is immutable, then those waiting in the buffer, « En attente », edited and deleted in place: `amend`, `discard`, by their place in
// the buffer): both views show the same threads. One whose first line is no longer as it was (`anchor`) closes the file, « sur une ancienne
// version ». A comment on the artifact as a whole (`line` 0) is not a line's and is not drawn here; a diff deposited is tinted by what its lines
// begin with.
import type { CardArtifact, CardFeedbackItem, CardUnit } from "../../utils/cards";
import type { Voice } from "~/utils/persona";
/** A comment on lines, as the page puts it in the card's buffer (it adds the type and the version). */
type SourceComment = Pick<CardFeedbackItem, "artifact" | "line" | "end_line" | "text" | "quote" | "files">;
type Range = { line: number; end_line: number };
const { t } = useI18n();

const props = defineProps<{ form: string; deposit: Pick<CardArtifact, "id" | "name" | "comments">; lines: readonly string[]; queued?: readonly CardFeedbackItem[]; who?: Voice; diff?: boolean; formatted?: boolean }>();
const emit = defineEmits<{ comment: [c: SourceComment]; amend: [index: number, text: string, files?: File[]]; discard: [index: number] }>();
const margin = computed(() => cardLineCommentable(props.form));
const units = computed(() => cardTextUnits(props.lines, !!props.formatted));
const director = computed<Voice>(() => props.who ?? directorVoice(null));
const start = ref<CardUnit | null>(null);   // the last unit marked alone: where a shift-click or a drag starts
const range = ref<Range | null>(null);   // the lines marked, tinted
const composing = ref(false);   // the field is open under the unit of the range's last line
const dragging = ref(false);
let before: { range: Range | null; composing: boolean } | null = null;   // what was there when the drag began, put back if it is cancelled
let opens = false;   // the drag began on a « + »: a range it marks opens the field
let travelled = false;   // the drag left its first unit: it marks a range
let suppress = false;   // the click that follows a drag over several units is the drag's, not a new mark
const mine = computed(() => (props.queued ?? []).map((c, index) => ({ ...c, index })).filter((c) => c.artifact === props.deposit.id));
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
const composerAt = computed(() => (range.value && composing.value ? units.value[cardUnitAt(units.value, range.value.end_line)]?.from ?? null : null));
const inRange = (u: CardUnit) => !!range.value && u.from <= range.value.end_line && u.to >= range.value.line;
const covered = (u: CardUnit) => noted.value.some((c) => u.from <= endOf(c) && u.to >= c.line);
const step = computed(() => ({
  shrink: !!range.value && cardUnitStep(units.value, range.value, -1) !== range.value,
  grow: !!range.value && cardUnitStep(units.value, range.value, 1) !== range.value,
}));
const unitOf = (el: Element | null): CardUnit | null => {
  const at = el?.closest("[data-from]");
  return at ? { from: Number(at.getAttribute("data-from")), to: Number(at.getAttribute("data-to")) } : null;
};
const alone = (u: CardUnit) => !!range.value && range.value.line === u.from && range.value.end_line === u.to;
function close() { range.value = null; start.value = null; composing.value = false; }
/** A click on a number: that unit marked (again: unmarked); with shift, the range from the last one marked alone. The field, if open, follows. */
function mark(u: CardUnit, e: MouseEvent) {
  if (e.shiftKey && start.value) { range.value = cardUnitRange(start.value, u); return; }
  if (alone(u) && !composing.value) { close(); return; }
  start.value = u;
  range.value = { line: u.from, end_line: u.to };
}
/** A click on a « + »: the field opens on the units marked if it is one of them, else on that unit alone; with shift, on the range from the last one marked alone. */
function ask(u: CardUnit, e: MouseEvent) {
  if (e.shiftKey && start.value) range.value = cardUnitRange(start.value, u);
  else if (!inRange(u)) { start.value = u; range.value = { line: u.from, end_line: u.to }; }
  composing.value = true;
}
/** A press on a number or a « + » (main button, no shift): a drag may begin there. */
function down(u: CardUnit, e: PointerEvent, plus: boolean) {
  suppress = false;
  if (e.button !== 0 || e.shiftKey) return;
  e.preventDefault();
  before = { range: range.value, composing: composing.value };
  opens = plus;
  travelled = false;
  dragging.value = true;
  start.value = u;
}
/** The pointer over a unit while a drag is on its way: once it left the first unit, the range goes to it. */
function over(e: Event) {
  if (!dragging.value || !start.value) return;
  const u = unitOf(e.target as Element | null);
  if (!u || (!travelled && u.from === start.value.from)) return;
  travelled = true;
  range.value = cardUnitRange(start.value, u);
}
/** The button up: a drag over several units marks them (and opens the field, from a « + »), and the click that may follow is the drag's;
 *  on one unit, the click that comes next decides. */
function up() {
  if (!dragging.value) return;
  dragging.value = false;
  if (travelled) { composing.value = opens || composing.value; suppress = true; }
  before = null;
}
const clicked = (then: () => void) => { if (suppress) { suppress = false; return; } then(); };
/** The pointer out of the table, or the press cancelled: what was marked before is put back. */
function leave() {
  if (!dragging.value) return;
  dragging.value = false;
  range.value = before?.range ?? null;
  composing.value = before?.composing ?? false;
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
const shown = (from: number) => here(from).sent.length > 0 || here(from).queued.length > 0 || here(from).open;
onMounted(() => { if (/^#L\d+$/.test(globalThis.location?.hash ?? "")) document.getElementById(globalThis.location.hash.slice(1))?.scrollIntoView?.({ block: "center" }); });
watch(() => props.deposit.id, () => { close(); dragging.value = false; before = null; });
</script>

<template>
  <section class="source" :class="{ 'source--formatted': formatted, 'source--margin': margin }" data-test="source" :aria-label="t('card.source.label', { name: deposit.name })" :data-dragging="dragging || undefined" @pointerover="over" @pointerup="up" @pointerleave="leave" @pointercancel="leave">
    <header class="source__head">
      <UIcon name="i-lucide-file-text" class="icon-s" />
      <b class="source__name mono">{{ deposit.name }}</b>
      <span v-if="mine.length" class="card-thread__pending" data-test="source-waiting">{{ t("card.source.waiting", { n: mine.length }, mine.length) }}</span>
      <small v-if="margin" class="source__hint" data-test="source-hint">{{ formatted ? t("card.source.hintBlocks") : t("card.source.hintLines") }}</small>
    </header>
    <div v-if="formatted" class="source__doc">
      <BaseMarkdown :text="lines.join('\n')" outlined class="card-doc card-doc--md" :class="{ 'card-doc--commentable': margin }">
        <template v-if="margin" #gutter="u">
          <span class="source__gut" :data-range="inRange(u) || undefined" :data-noted="covered(u) || undefined">
            <button type="button" class="source__add" :aria-label="t('card.source.commentLines', { span: cardSpanText({ line: u.from, end_line: u.to }) })" :title="t('card.diff.comment')" data-test="source-add" @pointerdown="down(u, $event, true)" @click="clicked(() => ask(u, $event))"><UIcon name="i-lucide-plus" /></button>
          </span>
        </template>
        <template #after="u">
          <CardArtifactNotes
            v-if="shown(u.from)" :name="deposit.name" :who="director" :sent="here(u.from).sent" :queued="here(u.from).queued" :range="here(u.from).open ? range : null" :can-shrink="step.shrink" :can-grow="step.grow"
            @add="add" @cancel="close" @step="(by) => (range = cardUnitStep(units, range!, by))" @amend="(i, text, files) => emit('amend', i, text, files)" @discard="(i) => emit('discard', i)"
          />
        </template>
      </BaseMarkdown>
    </div>
    <div v-else class="source__table mono" role="table">
      <template v-for="x in rows" :key="x.u.from">
        <div :id="`L${x.u.from}`" class="source__row" role="row" :data-from="x.u.from" :data-to="x.u.to" :data-kind="kind(x.text)" :data-range="inRange(x.u) || undefined" :data-noted="covered(x.u) || undefined" data-test="source-row">
          <span v-if="margin" class="source__n" role="cell" data-test="source-n" @pointerdown="down(x.u, $event, false)" @click="clicked(() => mark(x.u, $event))">
            {{ x.u.from }}
            <button type="button" class="source__add" :aria-label="t('card.diff.commentLine', { line: x.u.from })" :title="t('card.diff.comment')" data-test="source-add" @pointerdown.stop="down(x.u, $event, true)" @click.stop="clicked(() => ask(x.u, $event))"><UIcon name="i-lucide-plus" /></button>
          </span>
          <span v-else class="source__n" role="cell">{{ x.u.from }}</span>
          <code role="cell">{{ x.text || " " }}</code>
        </div>
        <div v-if="shown(x.u.from)" class="source__inset" role="row">
          <CardArtifactNotes
            :name="deposit.name" :who="director" :sent="here(x.u.from).sent" :queued="here(x.u.from).queued" :range="here(x.u.from).open ? range : null" :can-shrink="step.shrink" :can-grow="step.grow"
            @add="add" @cancel="close" @step="(by) => (range = cardUnitStep(units, range!, by))" @amend="(i, text, files) => emit('amend', i, text, files)" @discard="(i) => emit('discard', i)"
          />
        </div>
      </template>
    </div>
    <div v-if="old.length || lost.length" class="card-notes" data-test="source-old">
      <p v-for="(c, j) in old" :key="`o${j}`" class="card-thread card-thread__span" data-test="source-note-old">{{ t("card.diff.oldLine", { line: c.line, anchor: c.anchor }) }} — {{ c.text }}</p>
      <p v-for="c in lost" :key="`l${c.index}`" class="card-thread card-thread__span" data-test="source-note-lost">{{ t("card.review.pending") }} — {{ c.text }}</p>
    </div>
  </section>
</template>
