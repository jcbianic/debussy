<script setup lang="ts">
// The diff of the open file, alone: its path and its lines added and removed above, then its numbered rows, tinted (the numbers on
// each side are the brick's: nothing is counted here). A file cut short says so. The margin's « + » of a row opens a field under it;
// the comment is emitted (`comment`), the queue is the handler's. Under a row: the comments already sent, then those queued.
// The sent comments whose line is no longer in the diff (`outdated`), and the queued ones with no row, close the file.
import type { CardChange, CardReviewComment } from "../../utils/cards";
const { shortTime } = useFormat();
const { t } = useI18n();

const props = defineProps<{ file: CardChange; queued?: readonly CardReviewComment[] }>();
const emit = defineEmits<{ comment: [c: CardReviewComment] }>();
const open = ref<string | null>(null);   // the spot of the row whose field is open
const draft = ref("");
const mine = computed(() => (props.queued ?? []).filter((c) => c.path === props.file.path));
const rows = computed(() => props.file.rows.map((r) => {
  const spot = cardRowSpot(r);
  const here = (c: { line: number; side: string }) => !!spot && cardSpotKey(c) === cardSpotKey(spot);
  return { r, spot, key: spot ? cardSpotKey(spot) : "", sent: props.file.comments.filter((c) => !c.outdated && here(c)), queued: mine.value.filter(here) };
}));
const spots = computed(() => new Set(rows.value.flatMap((x) => (x.spot ? [x.key] : []))));
const lost = computed(() => mine.value.filter((c) => !spots.value.has(cardSpotKey(c))));
const old = computed(() => props.file.comments.filter((c) => c.outdated));
function ask(key: string) { open.value = open.value === key ? null : key; draft.value = ""; }
function add(spot: { line: number; side: "new" | "old" }) {
  const text = draft.value.trim();
  if (!text) return;
  emit("comment", { path: props.file.path, line: spot.line, side: spot.side, text });
  open.value = null;
  draft.value = "";
}
watch(() => props.file.path, () => { open.value = null; draft.value = ""; });
</script>

<template>
  <section class="card-diff" data-test="card-diff">
    <header class="card-diff__head">
      <b class="mono">{{ file.path }}</b>
      <span class="num"><i class="card-add">+{{ file.added }}</i> <i class="card-del">−{{ file.removed }}</i></span>
    </header>
    <div class="diff diff--rows mono">
      <template v-for="(x, i) in rows" :key="i">
        <div :data-kind="x.r.kind" :data-open="open === x.key && x.spot ? '' : undefined" data-test="card-row">
          <span class="diff__gut">
            <button v-if="x.spot" type="button" class="card-diff__add" :aria-label="t('card.diff.commentLine', { line: x.spot.line })" :title="t('card.diff.comment')" data-test="card-comment-add" @click="ask(x.key)">+</button>
          </span>
          <i class="diff__n" data-side="old">{{ x.r.old ?? "" }}</i><i class="diff__n" data-side="new">{{ x.r.new ?? "" }}</i><code>{{ x.r.text || " " }}</code>
        </div>
        <div v-if="x.sent.length || x.queued.length || (x.spot && open === x.key)" class="card-notes" data-test="card-notes">
          <p v-for="(c, j) in x.sent" :key="`s${j}`" class="card-note" data-test="card-note-sent"><small>{{ t("card.diff.sent", { who: c.actor_name, at: shortTime(c.at) }) }}</small>{{ c.text }}</p>
          <p v-for="(c, j) in x.queued" :key="`q${j}`" class="card-note" data-queued data-test="card-note-queued"><small>{{ t("card.diff.queued") }}</small>{{ c.text }}</p>
          <form v-if="x.spot && open === x.key" class="card-composer" data-test="card-composer" @submit.prevent="add(x.spot)">
            <textarea v-model="draft" class="card-composer__text" :aria-label="t('card.diff.yourComment', { path: file.path, line: x.spot.line })" :placeholder="t('card.diff.placeholder')" autofocus @keydown.ctrl.enter.prevent="add(x.spot)" @keydown.meta.enter.prevent="add(x.spot)" @keydown.esc="ask(x.key)" />
            <div class="card-composer__row">
              <button type="submit" class="card-composer__go" :disabled="!draft.trim()" data-test="card-comment-queue">{{ t("card.diff.enqueue") }}</button>
              <button type="button" @click="ask(x.key)">{{ t("card.cancel") }}</button>
              <small>{{ t("card.diff.hint") }}</small>
            </div>
          </form>
        </div>
      </template>
      <div v-if="old.length || lost.length" class="card-notes" data-test="card-notes-old">
        <p v-for="(c, j) in old" :key="`o${j}`" class="card-note" data-test="card-note-old"><small>{{ t("card.diff.old", { line: c.line, anchor: c.anchor }) }}</small>{{ c.text }}</p>
        <p v-for="(c, j) in lost" :key="`l${j}`" class="card-note" data-queued data-test="card-note-lost"><small>{{ t("card.diff.lost", { line: c.line }) }}</small>{{ c.text }}</p>
      </div>
    </div>
    <p v-if="file.truncated" class="card-diff__cut" data-test="card-diff-cut">{{ t("card.diff.cut") }}</p>
  </section>
</template>
