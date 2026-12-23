<script setup lang="ts">
// The diff of the open file: numbered rows, tinted; the numbers are the brick's (nothing is counted here). A range is one block (`data-range`), lengthened or shortened by `cardSpotStep`; a drag that crosses a hole keeps its last whole range.
// Every listener is on the list: none on `window`.
import type { CardDiffAct, CardDiffFocus } from "../../utils/cardDiffMove";
import { cardSamePull, type CardChange, type CardReviewComment } from "../../utils/cards.ts";
const { t } = useI18n();
const tongue = useTongue();

const SEEN_KEY = "v";
type Spot = { line: number; side: "new" | "old" };
const props = defineProps<{ file: CardChange; queued?: readonly CardReviewComment[]; seen?: boolean; next?: CardChange | null; rank?: { at: number; of: number }; focus?: CardDiffFocus | null }>();
const emit = defineEmits<{ comment: [c: CardReviewComment]; act: [a: CardDiffAct]; amend: [index: number, text: string, files: File[]]; discard: [index: number] }>();
const { range, dragging, draft, keep, can, step, close, stop, ask, down, over, up, leave } = trackCardSpotDrag(() => props.file.rows);
const filing = ref(false);
const spotOf = (r: { old: number | null; new: number | null }): Spot | null => cardRowSpot(r as never);
const covers = (c: { line: number; end_line?: number | null; side: string }) => (s: Spot | null) => !!s && s.side === c.side && s.line >= c.line && s.line <= (c.end_line ?? c.line);
const endOf = (c: { line: number; end_line?: number | null; side: string }): Spot => ({ line: c.end_line ?? c.line, side: c.side as "new" | "old" });
const whole = (c: { line: number; end_line?: number | null; side: string }) => !!cardSpotRange(props.file.rows, c, endOf(c));
const many = (c: { line: number; end_line?: number | null }) => !!c.end_line && c.end_line > c.line;
const mine = computed(() => (props.queued ?? []).flatMap((c, index) => (c.path === props.file.path && cardSamePull(c, props.file) ? [{ ...c, index }] : [])));   // `index`: its place in the whole queue, which `amend` and `discard` name
const onFile = computed(() => props.file.comments.filter(cardReviewOnFile));   // sent on the whole file: they never go with the lines, nor into the old ones
const queuedOnFile = computed(() => mine.value.filter(cardReviewOnFile));
const director = computed(() => directorVoice(null, tongue.value));
const edgesOf = (cs: readonly { line: number; end_line?: number | null; side: string }[]) => {
  const per = cs.map((c) => cardRangeEdges(props.file.rows, { line: c.line, end_line: c.end_line ?? c.line, side: c.side }));
  return props.file.rows.map((_, i) => per.map((e) => e[i]).find((e) => e) ?? null);
};
const rows = computed(() => { let heads = -1; const mark = range.value && edgesOf([range.value]); const notes = edgesOf([...props.file.comments.filter((c) => !c.outdated && whole(c)), ...mine.value.filter(whole)].filter(many)); return props.file.rows.map((r, i) => {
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
const lit = computed(() => (props.focus && props.focus.path === props.file.path ? props.focus.flash : null));
const flashed = (c: { line: number; end_line?: number | null; side: string }) => !!lit.value && c.side === lit.value.side && c.line === lit.value.line && (c.end_line ?? c.line) === lit.value.end_line;
/** Read once per file, not with `rows`, which a drag recomputes at each move of the pointer. */
const tokens = computed(() => cardDiffTokens(props.file.rows, props.file.path));
const hunks = computed(() => props.file.rows.filter((r) => r.kind === "hunk").length);
const lost = computed(() => mine.value.filter((c) => !cardReviewOnFile(c) && !whole(c)));
const old = computed(() => props.file.comments.filter((c) => !cardReviewOnFile(c) && (c.outdated || !whole(c))));
const lines = (c: { line: number; end_line?: number | null }) => (many(c) ? t("card.diff.manyLines", { span: cardSpanText(c) }) : t("card.diff.oneLine", { line: c.line }));
const root = ref<HTMLElement | null>(null);
const bar = ref<HTMLElement | null>(null);
const line = () => (parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0) + (bar.value?.offsetHeight ?? 0);
const reading = useReading(
  () => (rows.value, root.value ? [...root.value.querySelectorAll("[data-kind=hunk]")] : []),
  { line, end: () => root.value?.querySelector(".card-diff__foot, .card-diff__cut") ?? root.value?.querySelector(".diff--rows")?.lastElementChild },
);
watch(() => `${reading.value.at}|${reading.value.past}|${reading.value.end}`, () => emit("act", { here: { hunk: reading.value.at, past: reading.value.past, end: reading.value.end } }));
watch(() => props.focus?.seq, async () => {
  const f = props.focus;
  if (!f || f.path !== props.file.path || !root.value) return;
  for (const on of root.value.querySelectorAll("[data-flash]")) { on.removeAttribute("data-flash"); void (on as HTMLElement).offsetWidth; on.setAttribute("data-flash", ""); }
  const el = f.row === null ? root.value : root.value.querySelector(`[data-row="${f.row}"]`);
  if (!el || (f.row === null && el.getBoundingClientRect().top >= line())) return;
  el.scrollIntoView({ block: "start", behavior: f.row !== null && !f.flash && !globalThis.matchMedia?.("(prefers-reduced-motion: reduce)").matches ? "smooth" : "instant" });
}, { flush: "post" });
function toggleFile() { filing.value = !filing.value; }
function addFile(text: string, files: File[]) {
  if (!text) return;
  emit("comment", { path: props.file.path, line: 0, side: "new", text, ...(files.length ? { files } : {}) });
  filing.value = false;
}
function add(text: string, files: File[]) {
  const r = range.value;
  if (!text || !r) return;
  emit("comment", { path: props.file.path, line: r.line, ...(r.end_line > r.line ? { end_line: r.end_line } : {}), side: r.side, text, ...(props.file.pull ? { pull: props.file.pull } : {}), ...(files.length ? { files } : {}) });
  close();
}
watch(() => [props.file.path, props.file.pull], () => { close(); filing.value = false; stop(); });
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
