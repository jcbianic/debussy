<script setup lang="ts">
// The text of a file deposited on a card, numbered as the brick numbers it (nothing is counted here), drawn as a code review draws a file: a head
// with its name, then a table of « units », each carrying the lines it takes in the source: a line in the Source view, a block or a list item of
// the markdown in the Formatted view (`formatted`, drawn by BaseMarkdown from `lines.join("\n")`, the same lines the brick counts, never from
// another text, each unit around a BaseMarkdownBlock; it has no gutter: it reads as a document, the range and the passages commented are tinted and ruled on the block itself, and a selection comments; a bullet also has its own ✓ ✗ 💬). The Source view draws its lines as a code review does (CardTextUnit: its gutter says the line), with its gestures: hovering a unit shows a blue « + » on its number; a click on it opens the comment
// field in line, under it. A click on a number marks that unit, shift-click on a second number or « + » marks the range from it, a drag from a
// number or a « + » marks the units it passes over (pressing on the text starts nothing, so selecting and copying stay as they are); the marked
// units are tinted, and a « + » clicked inside them opens the field on all of them; the − and + of the field do it on a touch screen, where the
// « + » is always shown. Selecting text does as much in both views (`trackCardTextSelection`): a button « Commenter » under the end of the selection,
// a child of the root (not of a unit: no row's CSS moves it), opens the field on the units touched; a selection alone opens nothing, so copying stays as it is. Every listener of the
// gestures is on the table: none on `window` but the margin's, passive (`scroll`, `resize`: the threads follow the reading, `trackCardMarginNotes`; the selection's are on `document`, the one place `selectionchange` exists). The comment is emitted (`comment`, `{ line, end_line, mark? }`: 👍 👎 are offered in a markdown text that is not a diff), the buffer
// is the card's. Under a unit: the threads whose last line it holds (the deposit's own, an artifact is immutable, then those waiting in the
// buffer, « En attente »: those are at the rail, a card each, and the unit keeps their tint and, at its end, their number (`review.numbers`); hovering a unit lights its card
// and a card lit (`review.focus`) tints its passage, a click on a number reveals its card: `review`: what the page gives of the buffer): both views show the same threads; the Formatted view also draws the items waiting (read only) in its margin, each lit with its passage (`hover`, `data-queued`). One
// whose first line is no longer as it was (`anchor`) closes the file, « sur une ancienne version ». A comment on the artifact as a whole
// (`line` 0) is not a line's and is not drawn here; a diff deposited is tinted by what its lines begin with.
import type { CardArtifact, CardRevision } from "../../utils/cards";
import type { CardFeedbackItem, CardReview, CardSteps } from "../../utils/cardFeedback";
import type { CardUnit } from "../../utils/cardText";
import type { CardMargin } from "../../utils/cardMarginNotes";
import type { Voice } from "~/utils/persona";
/** A comment on lines, as the page puts it in the card's buffer (it adds the type and the version). */
type SourceComment = Pick<CardFeedbackItem, "artifact" | "line" | "end_line" | "text" | "quote" | "files" | "mark" | "excerpt" | "nth" | "strike">;
type Range = { line: number; end_line: number };
type Words = ReturnType<Document["createRange"]>;   // a DOM range (`Range` is a span of lines here)
const { t } = useI18n();

const props = defineProps<{ form: string; deposit: Pick<CardArtifact, "id" | "name" | "comments" | "proposals">; lines: readonly string[]; queued?: readonly CardFeedbackItem[]; review?: CardReview; who?: Voice; diff?: boolean; formatted?: boolean; revision?: CardRevision | null; version?: number }>();
const emit = defineEmits<{ comment: [c: SourceComment]; discard: [index: number]; formatted: [] }>();
const margin = computed(() => cardLineCommentable(props.form));
/** A passage of a markdown text, not of a diff, can be validated or invalidated (👍 👎), not only commented. */
const marks = computed(() => margin.value && !props.diff && cardArtifactIsMarkdown(props.deposit));
const units = computed(() => cardTextUnits(props.lines, !!props.formatted));
const director = computed<Voice>(() => props.who ?? directorVoice(null));
const start = ref<CardUnit | null>(null);   // the last unit marked alone: where a shift-click or a drag starts
const range = ref<Range | null>(null);   // the lines marked, tinted
const composing = ref(false);   // the field is open under the unit of the range's last line
const dragging = ref(false);
const root = ref<HTMLElement | null>(null);
const { picked, clear: unpick } = trackCardTextSelection(root, computed(() => margin.value && !composing.value));
let fromPick = false;   // the range marked is the selection's: it goes with it
let excerpt = "";   // the words the selection took, kept with the range it marked until the comment is added
let nth = 1;   // the rank of their occurrence in the text of the units touched, kept with them
let before: { range: Range | null; composing: boolean } | null = null;   // what was there when the drag began, put back if it is cancelled
let opens = false;   // the drag began on a « + »: a range it marks opens the field
let travelled = false;   // the drag left its first unit: it marks a range
let suppress = false;   // the click that follows a drag over several units is the drag's, not a new mark
const mine = computed(() => (props.queued ?? []).map((c, index) => ({ ...c, index })).filter((c) => c.artifact === props.deposit.id));
/** A line of a diff deposited is tinted by what it begins with (`diffKind`); context and the lines of any other text are not. */
const tint = (text: string) => { const k = props.diff ? diffKind(text) : undefined; return k === "ctx" ? undefined : k; };
/** The Changements view (`revision`: the text compared with the version before it) draws every line of both, a removed one with no gesture. A text with nothing changed says so instead. */
const changing = computed(() => !!props.revision && !props.formatted);
const unchanged = computed(() => !!props.revision && props.revision.added + props.revision.removed === 0);
/** Each line cut into tokens by the language of the deposit's name, read once per text (in Changements, per row: the removed lines too). */
const tokens = computed(() => highlight(changing.value ? props.revision!.rows.map((r) => r.text) : props.lines, props.deposit.name));
const endOf = (c: { line: number; end_line?: number | null }) => c.end_line || c.line;
const whole = (c: { line: number; end_line?: number | null }) => c.line >= 1 && endOf(c) >= c.line && endOf(c) <= props.lines.length;
/** The sent comments whose first line is still as it was; the others (another text under that number, or none) close the file. */
const live = computed(() => props.deposit.comments.filter((c) => c.line > 0 && props.lines[c.line - 1] === c.anchor && whole(c)));
const old = computed(() => props.deposit.comments.filter((c) => c.line > 0 && !live.value.includes(c)));
const queuedHere = computed(() => mine.value.filter((c) => (c.line ?? 0) > 0 && whole({ line: c.line!, end_line: c.end_line })).map((c) => ({ ...c, line: c.line! })));
const standing = computed(() => cardProposalsStanding(props.deposit.proposals ?? [], mine.value, props.deposit.id));
const tally = computed(() => cardProposalsTally(standing.value));
const proposalAt = computed(() => new Map(standing.value.map((s) => [s.line, s])));
const lineMarks = computed(() => cardLineMarks(live.value, mine.value, props.deposit.id));
/** A bullet of the Formatted view (not of a diff, a capture or the Source view) offers ✓ ✗ 💬; with `[Pn]` or not. */
const itemOf = (x: { unit: { block: { kind: string } } }) => marks.value && !!props.formatted && x.unit.block.kind === "list";
const hasItems = computed(() => !!props.formatted && marks.value && cardTextHasItems(props.lines));
/** The mark a bullet that is no proposal holds: the one waiting, else the one sent (the last one wins, ✓ and ✗ never both). */
const markOf = (u: CardUnit) => { if (proposalAt.value.has(u.from)) return undefined; const m = lineMarks.value.get(u.from); return m ? (m.pending ?? m.mark ?? undefined) : undefined; };
const stateOf = (u: CardUnit) => { const s = proposalAt.value.get(u.from); return s ? (s.pending ?? s.mark ?? "open") : undefined; };
const carryOf = (u: CardUnit) => proposalAt.value.get(u.from);
const armed = ref(false);   // the field was opened by the ✗ of a bullet or a proposal: its mark is armed
const sentAt = computed(() => cardNotesByUnit(units.value, live.value));
/** The pending items by the unit that ends them: their numbers are drawn there. */
/** The pending items by the unit that ends them, with what their number, their tint and their light need: the tags drawn there, and the notes of the margin. */
const queuedAt = computed(() => new Map([...cardNotesByUnit(units.value, queuedHere.value)].map(([from, list]) => [from, list.map((c) => ({ ...c, n: props.review?.numbers[c.index] ?? c.index + 1, kind: c.strike ? "strike" : c.mark ?? "comment", lit: props.review?.focus === c.index })).sort((a, b) => a.n - b.n)])));
const tagsAt = computed(() => new Map([...queuedAt.value].map(([from, list]) => [from, list.map(({ index, n, kind }) => ({ index, n, kind }))])));
const pendingOn = (u: CardUnit) => queuedHere.value.filter((c) => u.from <= endOf(c) && u.to >= c.line);
const lit = (u: CardUnit) => props.review?.focus != null && pendingOn(u).some((c) => c.index === props.review!.focus);
const waiting = (u: CardUnit) => (pendingOn(u).length ? { lit: lit(u), words: pendingOn(u).every((c) => cited.value.has(c.index)), strike: pendingOn(u).some((c) => c.strike), tags: tagsAt.value.get(u.from) ?? [] } : undefined);
/** The pending items whose words are highlighted in the text (`paint`): their unit is no longer tinted as a whole. Without the highlight API, or when the words are not found, none: the unit is tinted, as it was. */
const cited = ref<ReadonlySet<number>>(new Set());
/** The words of the open field are highlighted (`draft`): the unit of its range is then no longer tinted as a whole (card 524). */
const drafted = ref(false);
const self = Symbol("ArtifactSource");
/** The text of the units a comment is on, as drawn: each unit's own text, a line apart, and the text nodes that hold it with where each begins. The one builder of that text: where words are found (`locate`) and the rank of a selection (`nthAt`) both count on it. */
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
/** The range of an item's words in the text drawn: where they are found again (`cardExcerptSpan`, at their rank `nth`), cut at the text nodes that hold them. */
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
/** The rank of the occurrence of the words `p.excerpt` the selection starts on, counted in the text of the units it touches (`unitsText`, never in the excerpt nor in the selection's own text: they differ by a line break). The start is in the first text node that does not end before the selection:
 *  at its offset when the selection starts in it, else (a triple-click starts on an element) at the node's beginning. Read before the selection goes. */
function nthAt(p: { line: number; end_line: number; excerpt: string }): number {
  const selected = document.getSelection();
  const from = selected?.rangeCount ? selected.getRangeAt(0) : null;
  if (!from || !p.excerpt) return 1;
  const { text, chunks } = unitsText(p);
  const first = chunks.find((k) => from.comparePoint(k.node, k.node.length) >= 0);
  if (!first) return 1;
  return cardExcerptNth(text, p.excerpt, first.from + (first.node === from.startContainer ? from.startOffset : 0));
}
/** The words of the pending items, highlighted by the CSS Custom Highlight API (`CSS.highlights`, one highlight per kind): it adds nothing to the DOM that BaseMarkdown draws. */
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
/** The pointer over a unit lights the first card that aims at it, over anything else puts it out. */
let hovered: number | null = null;
function hover(e: Event) {
  const note = (e.target as Element | null)?.closest("[data-queued]");   // a note of the margin lights its own item, a unit the first that aims at it
  const u = unitOf(e.target as Element | null);
  const index = note ? Number(note.getAttribute("data-queued")) : u ? pendingOn(u)[0]?.index ?? null : null;
  if (index === hovered) return;
  hovered = index;
  props.review?.hover(index);
}
const pulsing = ref<{ line: number; end: number } | null>(null);   // the passage the rail, the bar or a docked line asked to go to: its units pulse once
const pulses = (u: CardUnit) => !!pulsing.value && u.from <= pulsing.value.end && u.to >= pulsing.value.line;
const lost = computed(() => mine.value.filter((c) => (c.line ?? 0) > 0 && !whole({ line: c.line!, end_line: c.end_line })));
const noted = computed(() => [...live.value, ...queuedHere.value].filter((c) => endOf(c) > c.line));
/** The unit the field is open under, by its first line: the one that holds the range's last line. */
const composerAt = computed(() => (range.value && composing.value ? units.value[cardUnitAt(units.value, range.value.end_line)]?.from ?? null : null));
const inRange = (u: CardUnit) => !!range.value && u.from <= range.value.end_line && u.to >= range.value.line;
const covered = (u: CardUnit) => noted.value.some((c) => u.from <= endOf(c) && u.to >= c.line);
/** The Formatted view rules every passage a comment (sent or waiting) is on, a single line included; the Source view tints only a range of lines (`covered`). */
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
/** A click on « Commenter »: the field opens on the units the selection touched, and the selection goes. */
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
/** « Supprimer » on the selection: the passage goes into the buffer as a strike on the words taken (the reason, if any, is written at the rail), and the selection goes. */
function strikePick() {
  const p = picked.value;
  if (!p) return;
  const rank = nthAt(p);
  emit("comment", { artifact: props.deposit.id, line: p.line, ...(p.end_line > p.line ? { end_line: p.end_line } : {}), quote: props.lines[p.line - 1] ?? "", text: "", ...(p.excerpt ? { excerpt: p.excerpt, ...(rank > 1 ? { nth: rank } : {}) } : {}), strike: true });
  unpick();
  document.getSelection()?.removeAllRanges();
}
/** The selection's strike is the page's ⌫: given while a selection is picked, taken back when it goes or the text does. */
watch(picked, (p) => props.review?.pick?.(p ? strikePick : null));
onBeforeUnmount(() => props.review?.pick?.(null));
/** The strike waiting on a whole unit, if the buffer holds one. */
const struckAt = (u: CardUnit) => mine.value.find((c) => c.strike && c.line === u.from && endOf({ ...c, line: u.from }) === u.to);
/** The button of a unit: strikes it whole (a bullet of the Formatted view), or takes the strike out when it is there. */
function strike(u: CardUnit) {
  const was = struckAt(u);
  if (was) { emit("discard", was.index); return; }
  const line = props.lines[u.from - 1] ?? "";
  emit("comment", { artifact: props.deposit.id, line: u.from, ...(u.to > u.from ? { end_line: u.to } : {}), quote: line, text: "", strike: true });
}
function close() { excerpt = ""; nth = 1; range.value = null; start.value = null; composing.value = false; armed.value = false; }
/** ✓ or ✗ on a bullet or a proposal: ✓ puts the mark in the buffer at once (on a bare ✓ already waiting, takes it out; over a ✗ it only emits its mark, the buffer's rule takes the ✗'s place); ✗ opens the field on the whole item with « invalidée » armed; 💬 opens it with no mark. */
function judge(u: CardUnit, mark: "conform" | "adjust") {
  if (mark === "conform") {
    const m = lineMarks.value.get(u.from);
    if (armed.value && composing.value && range.value?.line === u.from) close();
    if (m?.pending === "conform" && m.queued !== null && m.bare) emit("discard", m.queued);
    else if (m && !m.pending && m.mark === "conform") return;   // already sent: nothing to take out, nothing to add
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
function add(text: string, files: File[], mark?: "conform" | "adjust") {
  const r = range.value;
  if (!r) return;
  emit("comment", { artifact: props.deposit.id, line: r.line, ...(r.end_line > r.line ? { end_line: r.end_line } : {}), quote: props.lines[r.line - 1] ?? "", text, ...(excerpt ? { excerpt, ...(nth > 1 ? { nth } : {}) } : {}), ...(files.length ? { files } : {}), ...(mark ? { mark } : {}) });
  close();
}
const rows = computed(() => (changing.value
  ? props.revision!.rows.map((r, i) => ({ u: r.new ? { from: r.new, to: r.new } : null, text: r.text, kind: r.kind, old: r.old, tokens: cardTokensMarked(tokens.value[i]!, r.words ?? []) }))
  : units.value.map((u) => ({ u, text: props.lines[u.from - 1] ?? "", kind: tint(props.lines[u.from - 1] ?? ""), old: undefined, tokens: tokens.value[u.from - 1]! }))));
/** The Changements view folds the lines that did not change (`cardRevisionFold`): a band is unfolded by a click on it, by « Tout déplier », and while it holds the field's lines, the passage in focus or the line the address names. */
const bands = computed(() => (changing.value ? cardRevisionFold(props.revision!.rows, { context: 3, least: 4 }) : []));
const folds = computed(() => bands.value.filter((b) => "fold" in b).length);
const unfolded = ref<ReadonlySet<number>>(new Set());   // the bands a click opened, by their first row
const everything = ref(false);   // « Tout déplier »
const hashed = ref(0);   // the line the address names (`#L12`)
const focused = computed(() => { const c = props.review?.focus != null ? mine.value.find((x) => x.index === props.review!.focus) : undefined; return c?.line ? { line: c.line, end_line: c.end_line } : undefined; });   // the pending item whose card is lit: its passage is shown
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
/** What is inserted under a unit: its threads, and the field when the range ends there. */
const notes = (from: number) => ({ name: props.deposit.name, marks: marks.value, armed: armed.value, who: director.value, sent: here(from).sent, queued: here(from).queued, range: here(from).open ? range.value : null, canShrink: step.value.shrink, canGrow: step.value.grow });
const move = (by: 1 | -1) => { if (range.value) range.value = cardUnitStep(units.value, range.value, by); };
/** The Source view's gutter fits the longest number it says, the same for every row (the Formatted view has none). */
const digits = computed(() => Math.max(3, ...units.value.map((u) => cardSpanText({ line: u.from, end_line: u.to }).length)));
/** The address names a line (`#L12`, from the buffer): the unit that holds it is brought up, in either view. */
onMounted(async () => {
  const hash = globalThis.location?.hash ?? "";
  if (!/^#L\d+$/.test(hash)) return;
  hashed.value = Number(hash.slice(2));
  await nextTick();   // the band that holds it is unfolded first
  const u = units.value[cardUnitAt(units.value, Number(hash.slice(2)))];
  if (u) document.getElementById(`L${u.from}`)?.scrollIntoView?.({ block: "center" });
});
/** The threads of the margin (Formatted view): the insets of the sent and waiting comments, in the text's order. */
const fils = computed(() => (props.formatted ? cardMarginFils(units.value, cardNotesByUnit(units.value, [...live.value, ...queuedHere.value])) : []));
/** The one gesture that leads to a thread: its passage is brought to the first third of the screen and pulses. */
function reach(k: number) {
  const f = fils.value[k];
  if (!f) return;
  tracker.value?.bring(k);
  pulsing.value = null;
  void nextTick(() => { pulsing.value = { line: f.line, end: f.end }; });
}
const current = ref(-1);   // the thread read now (`trackCardMarginNotes` says it): the bar's « Fil k », -1 before the first
/** ‹ and › of the bar: the thread before or after the current one (› at -1 leads to the first). */
function stepThread(by: 1 | -1) { if (current.value < 0 && by < 0) return; reach(Math.min(fils.value.length - 1, Math.max(0, current.value + by))); }
/** j / k step through the threads: given while the Formatted view has some, taken back (only if still ours) when it has none or the text goes. */
const stepper: CardSteps = (by) => stepThread(by);
watch(() => !!fils.value.length, (has) => { if (has) props.review?.steps?.(stepper); else props.review?.steps?.(null, stepper); }, { immediate: true });
onBeforeUnmount(() => props.review?.steps?.(null, stepper));
/** A click on a docked line (↑ k, ↓ k) leads to its thread. */
function dockClick(e: MouseEvent) {
  const rank = Number((e.target as Element | null)?.closest<HTMLElement>(".source__inset[data-docked]")?.getAttribute("data-rank"));
  if (rank > 0) reach(rank - 1);
}
/** The rail asked to go to an item (`review.target`): in the Formatted view, to the thread that holds it; elsewhere the band that holds its line unfolds, the unit is brought up and pulses. */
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
/** The Formatted view's threads sit in the margin when the CSS says so: the util lays them out on the visible band, level with their passage, docked when it is out of it. */
const tracker = shallowRef<CardMargin | null>(null);
watch([root, () => props.formatted], ([el, formatted]) => { tracker.value?.stop(); tracker.value = el && formatted ? trackCardMarginNotes(el, () => fils.value, (k) => { current.value = k; }) : null; }, { flush: "post", immediate: true });
onBeforeUnmount(() => tracker.value?.stop());
watch(() => props.deposit.id, () => { close(); dragging.value = false; before = null; });
</script>

<template>
  <section ref="root" class="source" :class="{ 'source--margin': margin }" data-test="source" :data-view="formatted ? 'formatted' : changing ? 'changes' : 'source'" :aria-label="t('card.source.label', { name: deposit.name })" :style="formatted ? undefined : { '--sk-source-digits': digits }" :data-dragging="dragging || undefined" @mouseover="hover" @animationend="pulsing = null" @click="dockClick" @pointerover="over" @pointerup="up" @pointerleave="leave" @pointercancel="leave">
    <header class="source__head">
      <UIcon name="i-lucide-file-text" class="icon-s" />
      <b class="source__name mono">{{ deposit.name }}</b>
      <span v-if="mine.length" class="card-thread__pending" data-test="source-waiting">{{ t("card.source.waiting", { n: mine.length }, mine.length) }}</span>
      <small v-if="tally.total" class="source__tally" data-test="source-tally">{{ t("card.source.tally", { total: tally.total, open: tally.open }, tally.total) }}</small>
      <button v-if="folds && changing" type="button" class="source__all" data-test="source-fold-all" @click="foldAll">{{ everything ? t("card.source.foldAll") : t("card.source.unfoldAll") }}</button>
      <small v-if="changing && revision" class="source__hint" data-test="source-head-changes"><b>{{ t("card.source.changesHead", { from: revision.against, to: version }) }}</b> · {{ t("card.source.changesHelp") }}</small>
      <small v-else-if="margin" class="source__hint" data-test="source-hint"><template v-if="formatted && hasItems">{{ t("card.source.hintItems") }}</template><template v-else-if="formatted">{{ t("card.source.hintSelect") }}</template><template v-else>{{ t("card.source.hint") }}</template></small>
    </header>
    <CardMarginBar v-if="formatted && fils.length" :current="current" :count="fils.length" @step="stepThread" />
    <BaseMarkdown v-if="formatted" :text="lines.join('\n')" outlined page class="source__table source__table--md" role="table">
      <template #unit="x">
        <CardTextUnit :unit="x" :margin="margin" :numbered="false" :on="{ range: inRange(x) && !drafted, noted: annotated(x), pulse: pulses(x) }" :waiting="waiting(x)" :item="itemOf(x)" :strikes="itemOf(x) ? (struckAt(x) ? 'set' : 'can') : undefined" :mark="markOf(x)" :proposal="stateOf(x)" :carry="carryOf(x)" @judge="judged(x)($event)" @strike="strike(x)" @talk="open(x, false)" @reveal="review?.reveal($event)">
          <div class="md md--page"><BaseMarkdownBlock :block="x.unit.block" :under="x.under" :unit="x.unit" /></div>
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
