<script setup lang="ts">
// The source of a file of text deposited on a card, numbered as the brick numbers it (nothing is counted here): its rows, and, on a file's
// form, a margin on the left: the « + » of a row (in the gutter, at hover) opens a field under it; the comment is emitted (`comment`), the
// queue is the handler's. Under a row: the comments already sent on that line (the deposit's own, an artifact is immutable: they all
// belong to this version), then those queued. A comment on the artifact as a whole (`line` 0) is not a line's and is not drawn here; one whose line is no longer as it was (`anchor`) closes the file, « sur une ancienne version ».
// A capture has no margin (its comments are made on it as a whole); a diff deposited is tinted by what its lines begin with.
import type { CardArtifact, CardFeedbackItem } from "../../utils/cards";
/** A comment on a line, as the page puts it in the card's buffer (it adds the type and the version). */
type SourceComment = Pick<CardFeedbackItem, "artifact" | "line" | "text" | "quote" | "files">;
const { t } = useI18n();
const { shortTime } = useFormat();

const props = defineProps<{ form: string; deposit: Pick<CardArtifact, "id" | "name" | "comments">; lines: readonly string[]; queued?: readonly Pick<CardFeedbackItem, "artifact" | "line" | "text" | "files">[]; diff?: boolean }>();
const emit = defineEmits<{ comment: [c: SourceComment] }>();
const margin = computed(() => cardLineCommentable(props.form));
const open = ref<number | null>(null);   // the line whose field is open
const draft = ref("");
const attached = ref<File[]>([]);   // what goes with the comment being written
const mine = computed(() => (props.queued ?? []).filter((c) => c.artifact === props.deposit.id));
const kind = (text: string) => (!props.diff ? undefined : text.startsWith("@@") ? "hunk" : text.startsWith("+") ? "add" : text.startsWith("-") ? "del" : undefined);
const rows = computed(() => props.lines.map((text, i) => {
  const line = i + 1;
  return { line, text, kind: kind(text), sent: props.deposit.comments.filter((c) => c.line === line && c.anchor === text), queued: mine.value.filter((c) => c.line === line) };
}));
/** The sent comments whose line is no longer there as it was (another text under that number, or none): they close the file. */
const old = computed(() => props.deposit.comments.filter((c) => c.line > 0 && props.lines[c.line - 1] !== c.anchor));
function ask(line: number) { open.value = open.value === line ? null : line; draft.value = ""; attached.value = []; }
function add(line: number) {
  const text = draft.value.trim();
  if (!text) return;
  emit("comment", { artifact: props.deposit.id, line, quote: props.lines[line - 1] ?? "", text, ...(attached.value.length ? { files: attached.value } : {}) });
  open.value = null;
  draft.value = "";
  attached.value = [];
}
onMounted(() => { if (/^#L\d+$/.test(globalThis.location?.hash ?? "")) document.getElementById(globalThis.location.hash.slice(1))?.scrollIntoView?.({ block: "center" }); });
watch(() => props.deposit.id, () => { open.value = null; draft.value = ""; attached.value = []; });
</script>

<template>
  <section class="source mono" data-test="source" :aria-label="t('card.source.label', { name: deposit.name })">
    <template v-for="x in rows" :key="x.line">
      <div :id="`L${x.line}`" class="source__row" :data-kind="x.kind" :data-margin="margin || undefined" :data-open="open === x.line || undefined" data-test="source-row">
        <span v-if="margin" class="source__gut">
          <button type="button" class="card-diff__add" :aria-label="t('card.diff.commentLine', { line: x.line })" :title="t('card.diff.comment')" data-test="source-add" @click="ask(x.line)">+</button>
        </span>
        <i class="source__n">{{ x.line }}</i><code>{{ x.text || " " }}</code>
      </div>
      <div v-if="x.sent.length || x.queued.length || open === x.line" class="card-notes" data-test="source-notes">
        <p v-for="(c, j) in x.sent" :key="`s${j}`" class="card-note" data-test="source-note-sent"><small>{{ t("card.diff.sent", { who: c.actor_name, at: shortTime(c.at) }) }}</small>{{ c.text }}</p>
        <p v-for="(c, j) in x.queued" :key="`q${j}`" class="card-note" data-queued data-test="source-note-queued"><small>{{ t("card.diff.queued") }}</small>{{ c.text }}<small v-if="c.files?.length" data-test="source-note-files"> · {{ c.files.map((f) => f.name).join(", ") }}</small></p>
        <form v-if="open === x.line" class="card-composer" data-test="source-composer" @submit.prevent="add(x.line)">
          <BaseComposer v-model="draft" v-model:files="attached" surface="file-line" mode="form" :aria-label="t('card.diff.yourComment', { path: deposit.name, line: x.line })" :placeholder="t('card.diff.placeholder')" autofocus @keydown.esc="ask(x.line)" @submit="add(x.line)" />
          <div class="card-composer__row">
            <button type="submit" class="card-composer__go" :disabled="!draft.trim()" data-test="source-queue">{{ t("card.diff.enqueue") }}</button>
            <button type="button" @click="ask(x.line)">{{ t("card.cancel") }}</button>
            <small>{{ t("card.diff.hint") }}</small>
          </div>
        </form>
      </div>
    </template>
    <div v-if="old.length" class="card-notes" data-test="source-old">
      <p v-for="(c, j) in old" :key="`o${j}`" class="card-note" data-test="source-note-old"><small>{{ t("card.diff.oldLine", { line: c.line, anchor: c.anchor }) }}</small>{{ c.text }}</p>
    </div>
  </section>
</template>
