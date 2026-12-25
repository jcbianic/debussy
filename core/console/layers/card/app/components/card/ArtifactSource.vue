<script setup lang="ts">
// A deposited text, numbered as the brick numbers it and drawn as a code review: a table of units, each carrying its lines. The Formatted view draws `lines.join("\n")`, never another text.
// Every listener is on the table; none on `window` but the margin's, passive. The selection's are on `document`, the one place `selectionchange` exists.
import type { CardArtifact, CardRevision } from "../../utils/cards";
import type { CardFeedbackItem, CardReview, CardSteps } from "../../utils/cardFeedback";
import type { CardUnit } from "../../utils/cardText";
import type { CardMargin } from "../../utils/cardMarginNotes";
import type { Voice } from "~/utils/persona";
type SourceComment = Pick<CardFeedbackItem, "artifact" | "line" | "end_line" | "text" | "quote" | "files" | "mark" | "excerpt" | "nth" | "strike">;
type Range = { line: number; end_line: number };
type Words = ReturnType<Document["createRange"]>;   // not a DOM range: `Range` is a span of lines here
const { t } = useI18n();
const tongue = useTongue();

const props = defineProps<{ form: string; deposit: Pick<CardArtifact, "id" | "name" | "comments" | "proposals">; lines: readonly string[]; queued?: readonly CardFeedbackItem[]; review?: CardReview; who?: Voice; diff?: boolean; formatted?: boolean; revision?: CardRevision | null; version?: number }>();
const emit = defineEmits<{ comment: [c: SourceComment]; discard: [index: number]; formatted: [] }>();
const margin = computed(() => cardLineCommentable(props.form));
const marks = computed(() => margin.value && !props.diff && cardArtifactIsMarkdown(props.deposit));
const units = computed(() => cardTextUnits(props.lines, !!props.formatted));
const director = computed<Voice>(() => props.who ?? directorVoice(null, tongue.value));
const start = ref<CardUnit | null>(null);
const range = ref<Range | null>(null);
const composing = ref(false);
const dragging = ref(false);
const root = ref<HTMLElement | null>(null);
const { picked, clear: unpick } = trackCardTextSelection(root, computed(() => margin.value && !composing.value));
let fromPick = false;
let excerpt = "";
let nth = 1;
let before: { range: Range | null; composing: boolean } | null = null;
let opens = false;
let travelled = false;
let suppress = false;   // the click that follows a drag over several units is the drag's, not a new mark
const mine = computed(() => (props.queued ?? []).map((c, index) => ({ ...c, index })).filter((c) => c.artifact === props.deposit.id));
const tint = (text: string) => { const k = props.diff ? diffKind(text) : undefined; return k === "ctx" ? undefined : k; };
const changing = computed(() => !!props.revision && !props.formatted);
const unchanged = computed(() => !!props.revision && props.revision.added + props.revision.removed === 0);
const tokens = computed(() => highlight(changing.value ? props.revision!.rows.map((r) => r.text) : props.lines, props.deposit.name));
const endOf = (c: { line: number; end_line?: number | null }) => c.end_line || c.line;
const whole = (c: { line: number; end_line?: number | null }) => c.line >= 1 && endOf(c) >= c.line && endOf(c) <= props.lines.length;
const live = computed(() => props.deposit.comments.filter((c) => c.line > 0 && props.lines[c.line - 1] === c.anchor && whole(c)));
const old = computed(() => props.deposit.comments.filter((c) => c.line > 0 && !live.value.includes(c)));
const queuedHere = computed(() => mine.value.filter((c) => (c.line ?? 0) > 0 && whole({ line: c.line!, end_line: c.end_line })).map((c) => ({ ...c, line: c.line! })));
const standing = computed(() => cardProposalsStanding(props.deposit.proposals ?? [], mine.value, props.deposit.id));
const tally = computed(() => cardProposalsTally(standing.value));
const proposalAt = computed(() => new Map(standing.value.map((s) => [s.line, s])));
const lineMarks = computed(() => cardLineMarks(live.value, mine.value, props.deposit.id));
const itemOf = (x: { unit: { block: { kind: string } } }) => marks.value && !!props.formatted && x.unit.block.kind === "list";
const markOf = (u: CardUnit) => { if (proposalAt.value.has(u.from)) return undefined; const m = lineMarks.value.get(u.from); return m ? (m.pending ?? m.mark ?? undefined) : undefined; };
const stateOf = (u: CardUnit) => { const s = proposalAt.value.get(u.from); return s ? (s.pending ?? s.mark ?? "open") : undefined; };
const carryOf = (u: CardUnit) => proposalAt.value.get(u.from);
const armed = ref(false);
const sentAt = computed(() => cardNotesByUnit(units.value, live.value));
const queuedAt = computed(() => new Map([...cardNotesByUnit(units.value, queuedHere.value)].map(([from, list]) => [from, list.map((c) => ({ ...c, n: props.review?.numbers[c.index] ?? c.index + 1, kind: c.strike ? "strike" : c.mark ?? "comment", lit: props.review?.focus === c.index })).sort((a, b) => a.n - b.n)])));
const tagsAt = computed(() => new Map([...queuedAt.value].map(([from, list]) => [from, list.map(({ index, n, kind }) => ({ index, n, kind }))])));
const pendingOn = (u: CardUnit) => queuedHere.value.filter((c) => u.from <= endOf(c) && u.to >= c.line);
const lit = (u: CardUnit) => props.review?.focus != null && pendingOn(u).some((c) => c.index === props.review!.focus);
const waiting = (u: CardUnit) => (pendingOn(u).length ? { lit: lit(u), words: pendingOn(u).every((c) => cited.value.has(c.index)), strike: pendingOn(u).some((c) => c.strike), tags: tagsAt.value.get(u.from) ?? [] } : undefined);
/** Without the highlight API, or when the words are not found, the unit is tinted as a whole. */
const cited = ref<ReadonlySet<number>>(new Set());
const drafted = ref(false);
const self = Symbol("ArtifactSource");
/** The one builder of the drawn text: `locate` and `nthAt` both count on it. */
function unitsText(c: { line: number; end_line?: number | null }): { text: string; chunks: { node: Text; from: number }[] } {
  const cells = [...(root.value?.querySelectorAll("[data-from]") ?? [])].filter((u) => Number(u.getAttribute("data-from")) <= endOf(c) && Number(u.getAttribute("data-to")) >= c.line).map((u) => u.querySelector(".source__cell") ?? u);
  const chunks: { node: Text; from: number }[] = [];
  let text = "";
  for (const cell of cells) {
    if (text) text += "\n";
    const walk = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) { chunks.push({ node: n as Text, from: text.length }); text += n.textContent; }
  }
  return { text, chunks };
}
function locate(c: { line: number; end_line?: number | null; excerpt?: string; nth?: number | null }): Words | null {
  const { text, chunks } = unitsText(c);
  const span = c.excerpt ? cardExcerptSpan(text, c.excerpt, c.nth ?? 1) : null;
  if (!span) return null;
  const at = (offset: number, end: boolean) => chunks.findLast((k) => (end ? k.from < offset : k.from <= offset));
  const [first, last] = [at(span.start, false), at(span.end, true)];
  if (!first || !last) return null;
  const range = document.createRange();
  range.setStart(first.node, span.start - first.from);
  range.setEnd(last.node, span.end - last.from);
  return range;
}
/** The rank is counted in the text of the units touched (`unitsText`), never in the excerpt or the selection's text: they differ by a line break. A triple-click starts on an element, so the start is then the node's beginning. */
function nthAt(p: { line: number; end_line: number; excerpt: string }): number {
  const selected = document.getSelection();
  const from = selected?.rangeCount ? selected.getRangeAt(0) : null;
  if (!from || !p.excerpt) return 1;
  const { text, chunks } = unitsText(p);
  const first = chunks.find((k) => from.comparePoint(k.node, k.node.length) >= 0);
  if (!first) return 1;
  return cardExcerptNth(text, p.excerpt, first.from + (first.node === from.startContainer ? from.startOffset : 0));
}
/** Adds nothing to the DOM that BaseMarkdown draws. */
function paint() {
  const registry = globalThis.CSS?.highlights;
  if (!registry || typeof Highlight === "undefined") return;
  const ranges: Record<string, Words[]> = {};
  const found = new Set<number>();
  for (const c of queuedHere.value) {
    const range = c.excerpt ? locate(c) : null;
    if (!range) continue;
    (ranges[c.strike ? "strike" : c.mark ?? "comment"] ??= []).push(range);
    found.add(c.index);
  }
  for (const c of live.value) {
    const under = c.excerpt ? locate(c) : null;
    if (under) (ranges.sent ??= []).push(under);
  }
  const draft = composing.value && range.value && excerpt ? locate({ ...range.value, excerpt, nth }) : null;
  if (draft) ranges.draft = [draft];
  cardHighlightsPublish(self, ranges);
  cited.value = found;
  drafted.value = !!draft;
}
const unpaint = () => cardHighlightsPublish(self, null);
onMounted(paint);
watch([queuedHere, live, () => props.lines, () => props.formatted, () => props.revision, range, composing], paint, { flush: "post" });
onBeforeUnmount(unpaint);
let hovered: number | null = null;
function hover(e: Event) {
  const note = (e.target as Element | null)?.closest("[data-queued]");
  const u = unitOf(e.target as Element | null);
  const index = note ? Number(note.getAttribute("data-queued")) : u ? pendingOn(u)[0]?.index ?? null : null;
  if (index === hovered) return;
  hovered = index;
  props.review?.hover(index);
}
const pulsing = ref<{ line: number; end: number } | null>(null);
const pulses = (u: CardUnit) => !!pulsing.value && u.from <= pulsing.value.end && u.to >= pulsing.value.line;
const lost = computed(() => mine.value.filter((c) => (c.line ?? 0) > 0 && !whole({ line: c.line!, end_line: c.end_line })));
const noted = computed(() => [...live.value, ...queuedHere.value].filter((c) => endOf(c) > c.line));
const composerAt = computed(() => (range.value && composing.value ? units.value[cardUnitAt(units.value, range.value.end_line)]?.from ?? null : null));
const inRange = (u: CardUnit) => !!range.value && u.from <= range.value.end_line && u.to >= range.value.line;
const covered = (u: CardUnit) => noted.value.some((c) => u.from <= endOf(c) && u.to >= c.line);
/** The Formatted view rules every passage, a single line included; the Source view tints only a range of lines (`covered`). */
const annotated = (u: CardUnit) => [...live.value, ...queuedHere.value].some((c) => u.from <= endOf(c) && u.to >= c.line);
const step = computed(() => ({
  shrink: !!range.value && cardUnitStep(units.value, range.value, -1) !== range.value,
  grow: !!range.value && cardUnitStep(units.value, range.value, 1) !== range.value,
}));
const unitOf = (el: Element | null): CardUnit | null => {
  const at = el?.closest("[data-from]");
  return at ? { from: Number(at.getAttribute("data-from")), to: Number(at.getAttribute("data-to")) } : null;
};
const alone = (u: CardUnit) => !!range.value && range.value.line === u.from && range.value.end_line === u.to;
watch(picked, (p) => {
  if (p) { range.value = { line: p.line, end_line: p.end_line }; fromPick = true; }
  else if (fromPick && !composing.value) { range.value = null; fromPick = false; }
});
const askLabel = computed(() => {
  const p = picked.value;
  return !p ? "" : p.end_line > p.line ? t("card.review.commentLines", { from: p.line, to: p.end_line }) : t("card.diff.commentLine", { line: p.line });
});
function pick() {
  const p = picked.value;
  if (!p) return;
  const first = units.value[cardUnitAt(units.value, p.line)];
  start.value = first ?? null;
  range.value = { line: p.line, end_line: p.end_line };
  fromPick = false;
  excerpt = p.excerpt;
  nth = nthAt(p);
  composing.value = true;
  unpick();
  document.getSelection()?.removeAllRanges();
}
function strikePick() {
  const p = picked.value;
  if (!p) return;
  const rank = nthAt(p);
  emit("comment", { artifact: props.deposit.id, line: p.line, ...(p.end_line > p.line ? { end_line: p.end_line } : {}), quote: props.lines[p.line - 1] ?? "", text: "", ...(p.excerpt ? { excerpt: p.excerpt, ...(rank > 1 ? { nth: rank } : {}) } : {}), strike: true });
  unpick();
  document.getSelection()?.removeAllRanges();
}
watch(picked, (p) => props.review?.pick?.(p ? strikePick : null));
onBeforeUnmount(() => props.review?.pick?.(null));
const struckAt = (u: CardUnit) => mine.value.find((c) => c.strike && c.line === u.from && endOf({ ...c, line: u.from }) === u.to);
function strike(u: CardUnit) {
  const was = struckAt(u);
  if (was) { emit("discard", was.index); return; }
  const line = props.lines[u.from - 1] ?? "";
  emit("comment", { artifact: props.deposit.id, line: u.from, ...(u.to > u.from ? { end_line: u.to } : {}), quote: line, text: "", strike: true });
}
function close() { excerpt = ""; nth = 1; range.value = null; start.value = null; composing.value = false; armed.value = false; }
/** Over a ✗ already waiting, ✓ only emits its mark: the buffer's rule takes the ✗'s place. */
function judge(u: CardUnit, mark: "conform" | "adjust") {
  if (mark === "conform") {
    const m = lineMarks.value.get(u.from);
    if (armed.value && composing.value && range.value?.line === u.from) close();
    if (m?.pending === "conform" && m.queued !== null && m.bare) emit("discard", m.queued);
    else if (m && !m.pending && m.mark === "conform") return;
    else emit("comment", { artifact: props.deposit.id, line: u.from, ...(u.to > u.from ? { end_line: u.to } : {}), quote: props.lines[u.from - 1] ?? "", text: "", mark });
    return;
  }
  open(u, true);
}
function open(u: CardUnit, arm: boolean) {
  start.value = u;
  range.value = { line: u.from, end_line: u.to };
  armed.value = arm;
  composing.value = true;
}
const judged = (u: CardUnit) => (mark: "conform" | "adjust") => judge(u, mark);
function mark(u: CardUnit, e: MouseEvent) {
  if (e.shiftKey && start.value) { range.value = cardUnitRange(start.value, u); return; }
  if (alone(u) && !composing.value) { close(); return; }
  start.value = u;
  range.value = { line: u.from, end_line: u.to };
}
function ask(u: CardUnit, e: MouseEvent) {
  if (e.shiftKey && start.value) range.value = cardUnitRange(start.value, u);
  else if (!inRange(u)) { start.value = u; range.value = { line: u.from, end_line: u.to }; }
  composing.value = true;
}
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
function over(e: Event) {
  if (!dragging.value || !start.value) return;
  const u = unitOf(e.target as Element | null);
  if (!u || (!travelled && u.from === start.value.from)) return;
  travelled = true;
  range.value = cardUnitRange(start.value, u);
}
/** A drag over several units marks them; the click that may follow is the drag's. */
function up() {
  if (!dragging.value) return;
  dragging.value = false;
  if (travelled) { composing.value = opens || composing.value; suppress = true; }
  before = null;
}
const clicked = (then: () => void) => { if (suppress) { suppress = false; return; } then(); };
function leave() {
  if (!dragging.value) return;
  dragging.value = false;
  range.value = before?.range ?? null;
  composing.value = before?.composing ?? false;
  before = null;
}
function add(text: string, files: File[], mark?: "conform" | "adjust") {
  const r = range.value;
  if (!r) return;
  emit("comment", { artifact: props.deposit.id, line: r.line, ...(r.end_line > r.line ? { end_line: r.end_line } : {}), quote: props.lines[r.line - 1] ?? "", text, ...(excerpt ? { excerpt, ...(nth > 1 ? { nth } : {}) } : {}), ...(files.length ? { files } : {}), ...(mark ? { mark } : {}) });
  close();
}
const rows = computed(() => (changing.value
  ? props.revision!.rows.map((r, i) => ({ u: r.new ? { from: r.new, to: r.new } : null, text: r.text, kind: r.kind, old: r.old, tokens: cardTokensMarked(tokens.value[i]!, r.words ?? []) }))
  : units.value.map((u) => ({ u, text: props.lines[u.from - 1] ?? "", kind: tint(props.lines[u.from - 1] ?? ""), old: undefined, tokens: tokens.value[u.from - 1]! }))));
const bands = computed(() => (changing.value ? cardRevisionFold(props.revision!.rows, { context: 3, least: 4 }) : []));
const folds = computed(() => bands.value.filter((b) => "fold" in b).length);
const unfolded = ref<ReadonlySet<number>>(new Set());
const everything = ref(false);
const hashed = ref(0);
const focused = computed(() => { const c = props.review?.focus != null ? mine.value.find((x) => x.index === props.review!.focus) : undefined; return c?.line ? { line: c.line, end_line: c.end_line } : undefined; });
const holds = (b: { from: number; to: number }) => props.revision!.rows.slice(b.from, b.to + 1).some((r) => !!r.new && (r.new === hashed.value || (composing.value && !!range.value && r.new >= range.value.line && r.new <= range.value.end_line) || (!!focused.value && r.new >= focused.value.line && r.new <= endOf(focused.value))));
const entries = computed(() => {
  type Entry = { key: string | number; x?: (typeof rows.value)[number]; band?: Extract<(typeof bands.value)[number], { fold: true }> };
  if (!changing.value) return rows.value.map((x): Entry => ({ x, key: x.u!.from }));
  return bands.value.flatMap((b, k): Entry[] => {
    if ("row" in b) return [{ x: rows.value[b.row]!, key: `r${b.row}` }];
    if (everything.value || unfolded.value.has(b.from) || holds(b)) return rows.value.slice(b.from, b.to + 1).map((x, j) => ({ x, key: `r${b.from + j}` }));
    return [{ band: b, key: `b${k}` }];
  });
});
const unfold = (from: number) => { unfolded.value = new Set([...unfolded.value, from]); };
const foldAll = () => { everything.value = !everything.value; unfolded.value = new Set(); };
const here = (from: number) => ({ sent: sentAt.value.get(from) ?? [], queued: props.formatted ? queuedAt.value.get(from) ?? [] : [], open: composerAt.value === from && !dragging.value });
const shown = (from: number) => here(from).sent.length > 0 || here(from).queued.length > 0 || here(from).open;
const notes = (from: number) => ({ name: props.deposit.name, marks: marks.value, armed: armed.value, who: director.value, sent: here(from).sent, queued: here(from).queued, range: here(from).open ? range.value : null, canShrink: step.value.shrink, canGrow: step.value.grow });
const move = (by: 1 | -1) => { if (range.value) range.value = cardUnitStep(units.value, range.value, by); };
const digits = computed(() => Math.max(3, ...units.value.map((u) => cardSpanText({ line: u.from, end_line: u.to }).length)));
onMounted(async () => {
  const hash = globalThis.location?.hash ?? "";
  if (!/^#L\d+$/.test(hash)) return;
  hashed.value = Number(hash.slice(2));
  await nextTick();
  const u = units.value[cardUnitAt(units.value, Number(hash.slice(2)))];
  if (u) document.getElementById(`L${u.from}`)?.scrollIntoView?.({ block: "center" });
});
const fils = computed(() => (props.formatted ? cardMarginFils(units.value, cardNotesByUnit(units.value, [...live.value, ...queuedHere.value])) : []));
function reach(k: number) {
  const f = fils.value[k];
  if (!f) return;
  tracker.value?.bring(k);
  pulsing.value = null;
  void nextTick(() => { pulsing.value = { line: f.line, end: f.end }; });
}
const current = ref(-1);
function stepThread(by: 1 | -1) { if (current.value < 0 && by < 0) return; reach(Math.min(fils.value.length - 1, Math.max(0, current.value + by))); }
const stepper: CardSteps = (by) => stepThread(by);
watch(() => !!fils.value.length, (has) => { if (has) props.review?.steps?.(stepper); else props.review?.steps?.(null, stepper); }, { immediate: true });
onBeforeUnmount(() => props.review?.steps?.(null, stepper));
/** Under a finger nothing hovers: a tap on a line opens its field. A tap on a control, on a thread or at the end of a selection is not one. */
function tapped(e: MouseEvent): boolean {
  const el = e.target as Element;
  const row = margin.value && !composing.value && (e as PointerEvent).pointerType === "touch" && !el.closest("button, a, input, textarea, .source__inset") && !window.getSelection()?.toString() ? el.closest<HTMLElement>(".source__row[data-from]") : null;
  const u = row ? units.value[cardUnitAt(units.value, Number(row.dataset.from))] : undefined;
  if (u) open(u, false);
  return !!u;
}
function dockClick(e: MouseEvent) {
  if (tapped(e)) return;
  const rank = Number((e.target as Element | null)?.closest<HTMLElement>(".source__inset[data-docked]")?.getAttribute("data-rank"));
  if (rank > 0) reach(rank - 1);
}
watch(() => props.review?.target, async (target) => {
  const item = target ? mine.value.find((c) => c.index === target.index) : undefined;
  if (!item?.line) return;
  if (props.formatted) {
    const key = units.value[cardUnitAt(units.value, item.end_line || item.line)]?.from;
    const k = fils.value.findIndex((f) => f.key === key);
    if (k >= 0) reach(k);
    return;
  }
  hashed.value = item.line;
  pulsing.value = null;
  await nextTick();
  const u = units.value[cardUnitAt(units.value, item.line)];
  if (!u) return;
  document.getElementById(`L${u.from}`)?.scrollIntoView?.({ block: "center" });
  pulsing.value = { line: u.from, end: u.to };
});
const tracker = shallowRef<CardMargin | null>(null);
watch([root, () => props.formatted], ([el, formatted]) => { tracker.value?.stop(); tracker.value = el && formatted ? trackCardMarginNotes(el, () => fils.value, (k) => { current.value = k; }) : null; }, { flush: "post", immediate: true });
onBeforeUnmount(() => tracker.value?.stop());
watch(() => props.deposit.id, () => { close(); dragging.value = false; before = null; });
</script>

<template>
  <section ref="root" class="source" :class="{ 'source--margin': margin, 'card-sheet': formatted }" data-test="source" :data-view="formatted ? 'formatted' : changing ? 'changes' : 'source'" :aria-label="t('card.source.label', { name: deposit.name })" :style="formatted ? undefined : { '--sk-source-digits': digits }" :data-dragging="dragging || undefined" @mouseover="hover" @animationend="pulsing = null" @click="dockClick" @pointerover="over" @pointerup="up" @pointerleave="leave" @pointercancel="leave">
    <header v-if="!formatted" class="source__head">
      <UIcon name="i-lucide-file-text" class="icon-s" />
      <b class="source__name mono">{{ deposit.name }}</b>
      <span v-if="mine.length" class="card-thread__pending" data-test="source-waiting">{{ t("card.source.waiting", { n: mine.length }, mine.length) }}</span>
      <small v-if="tally.total" class="source__tally" data-test="source-tally">{{ t("card.source.tally", { total: tally.total, open: tally.open }, tally.total) }}</small>
      <button v-if="folds && changing" type="button" class="source__all" data-test="source-fold-all" @click="foldAll">{{ everything ? t("card.source.foldAll") : t("card.source.unfoldAll") }}</button>
      <small v-if="changing && revision" class="source__hint" data-test="source-head-changes"><b>{{ t("card.source.changesHead", { from: revision.against, to: version }) }}</b> · {{ t("card.source.changesHelp") }}</small>
      <template v-else-if="margin"><small class="source__hint" data-test="source-hint">{{ t("card.source.hint") }}</small><small class="source__hint source__touch" data-test="source-hint-touch">{{ t("card.source.hintTouch") }}</small></template>
    </header>
    <div v-if="formatted && margin" class="source__hint source__touch" data-test="source-hint-touch">{{ t("card.source.hintTouch") }}</div>
    <CardMarginBar v-if="formatted && (fils.length || mine.length || tally.total)" :current="current" :count="fils.length" :waiting="mine.length" :tally="tally" @step="stepThread" />
    <BaseMarkdown v-if="formatted" :text="lines.join('\n')" outlined page class="source__table source__table--md" role="table">
      <template #unit="x">
        <CardTextUnit :unit="x" :margin="margin" :numbered="false" :on="{ range: inRange(x) && !drafted, noted: annotated(x), pulse: pulses(x) }" :waiting="waiting(x)" :item="itemOf(x)" :strikes="itemOf(x) ? (struckAt(x) ? 'set' : 'can') : undefined" :mark="markOf(x)" :proposal="stateOf(x)" :carry="carryOf(x)" @judge="judged(x)($event)" @strike="strike(x)" @talk="open(x, false)" @reveal="review?.reveal($event)">
          <div class="md md--page" :data-first="x.first || undefined" :data-last="(x.last && !shown(x.from)) || undefined"><BaseMarkdownBlock :block="x.unit.block" :under="x.under" :unit="x.unit" /></div>
          <template v-if="shown(x.from)" #notes>
            <CardArtifactNotes v-bind="notes(x.from)" @add="add" @cancel="close" @step="move" />
          </template>
        </CardTextUnit>
      </template>
    </BaseMarkdown>
    <p v-else-if="unchanged" class="source__same" data-test="source-nochange">{{ t("card.source.changesSame", { from: revision!.against }) }} · <button type="button" class="card-version-old__latest" @click="emit('formatted')">{{ t("card.source.changesRead", { to: version }) }}</button></p>
    <div v-else class="source__table source__table--lines" :class="{ 'source__table--changes': changing }" role="table">
      <template v-for="{ x, band, key } in entries" :key="key">
        <button v-if="band" type="button" class="source__fold" :aria-label="t('card.source.unfold', { n: band.count }, band.count)" data-test="source-fold" @click="unfold(band.from)">
          <UIcon name="i-lucide-unfold-vertical" class="icon-s" /><span>{{ t("card.source.folded", { n: band.count }, band.count) }}</span><small v-if="band.title" class="source__fold-in">{{ band.title }}</small>
        </button>
        <template v-else-if="x">
        <div v-if="!x.u" class="source__row" data-kind="del" role="row" data-test="source-removed">
          <span class="source__o" role="cell">{{ x.old }}</span><span class="source__n" role="cell" />
          <div class="source__cell" role="cell"><i class="source__sign" aria-hidden="true">−</i><code><BaseTokens v-if="x.text" :tokens="x.tokens" /><template v-else>{{ " " }}</template></code></div>
        </div>
        <CardTextUnit v-else :unit="x.u" :margin="margin" :old="x.old" :on="{ range: inRange(x.u) && !drafted, noted: covered(x.u), pulse: pulses(x.u) }" :waiting="waiting(x.u)" :kind="x.kind" :proposal="stateOf(x.u)" :carry="carryOf(x.u)" @judge="judged(x.u)($event)" @reveal="review?.reveal($event)" @press="(e, plus) => down(x.u!, e, plus)" @mark="(e) => clicked(() => mark(x.u!, e))" @ask="(e) => clicked(() => ask(x.u!, e))">
          <code><BaseTokens v-if="x.text" :tokens="x.tokens" /><template v-else>{{ " " }}</template></code>
          <template v-if="shown(x.u.from)" #notes>
            <CardArtifactNotes v-bind="notes(x.u.from)" @add="add" @cancel="close" @step="move" />
          </template>
        </CardTextUnit>
        </template>
      </template>
    </div>
    <div v-if="old.length || lost.length" class="card-notes" data-test="source-old">
      <p v-for="(c, j) in old" :key="`o${j}`" class="card-thread card-thread__span" data-test="source-note-old">{{ t("card.diff.oldLine", { line: c.line, anchor: c.anchor }) }} — {{ c.text }}</p>
      <p v-for="c in lost" :key="`l${c.index}`" class="card-thread card-thread__span" data-test="source-note-lost">{{ t("card.review.pending") }} — {{ c.text }}</p>
    </div>
    <span v-if="picked" class="source__bar" :style="{ left: `${picked.x}px`, top: `${picked.y}px` }" data-ask>
      <button type="button" class="source__ask" :aria-label="askLabel" data-ask data-test="source-ask" @pointerdown.prevent @click="pick"><UIcon name="i-lucide-plus" />{{ t("card.source.ask") }} <b>{{ cardSpanText(picked) }}</b></button>
      <button type="button" class="source__ask source__ask--strike" :aria-label="t('card.source.strikeSel')" data-ask data-test="source-strike-sel" @pointerdown.prevent @click="strikePick"><UIcon name="i-lucide-strikethrough" />{{ t("card.source.strike") }}</button>
    </span>
  </section>
</template>
