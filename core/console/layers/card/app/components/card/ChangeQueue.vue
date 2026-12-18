<script setup lang="ts">
// The review's queue (the diff's, or the lines of a file of text: anything with a path, a line, perhaps an end_line, and a text), « En attente (n) »: each comment with its file and line, taken back (`discard`) or reworded (`amend`), and the
// button that sends them all as one batch (`send`). An entry is a button that goes to its comment in the diff (`goto`, by its index), unless `present` says its file is not in the diff read: it is then dimmed, and its title says why. What the gateway refused is said under it, the queue kept. Nothing is sent by itself; where a verdict awaits, the `finish` slot stands in for the send with the way to it (card 560).

const { t } = useI18n();
defineProps<{ queue: readonly { path: string; line: number; end_line?: number | null; text: string; files?: File[] }[]; present?: (path: string) => boolean; sending?: boolean; failure?: string }>();
const emit = defineEmits<{ send: []; goto: [index: number]; discard: [index: number]; amend: [index: number, text: string, files: File[]] }>();
const editing = ref<number | null>(null);
const draft = ref("");
const attached = ref<File[]>([]);   // the files of the comment being reworded
function edit(i: number, text: string, files: File[] = []) { editing.value = i; draft.value = text; attached.value = files; }
function save(i: number) {
  const text = draft.value.trim();
  if (text) emit("amend", i, text, attached.value);
  editing.value = null;
}
</script>

<template>
  <section class="card-review-queue" :aria-label="t('card.queue.label')" data-test="card-queue">
    <h3 data-test="card-queue-title">{{ t("card.queue.title", { n: queue.length }) }}</h3>
    <p v-if="!queue.length" class="card-review-queue__none">{{ t("card.queue.none") }}</p>
    <ul v-else role="list">
      <li v-for="(c, i) in queue" :key="i" data-test="card-queued">
        <button type="button" class="card-review-queue__goto mono" :disabled="present && !present(c.path)" :title="present && !present(c.path) ? t('card.queue.absent') : t('card.queue.goto')" data-test="card-queued-goto" @click="emit('goto', i)">{{ cardReviewOnFile(c) ? c.path : `${c.path}:${cardSpanText(c, "-")}` }}</button>
        <template v-if="editing === i">
          <BaseComposer v-model="draft" v-model:files="attached" surface="review-line" mode="form" :aria-label="t('card.queue.edit')" @keydown.esc="editing = null" @submit="save(i)" />
          <span class="card-review-queue__acts"><button type="button" data-test="card-queued-save" @click="save(i)">{{ t("card.queue.save") }}</button><button type="button" @click="editing = null">{{ t("card.cancel") }}</button></span>
        </template>
        <template v-else>
          <span>{{ c.text }}<small v-if="c.files?.length" data-test="card-queued-files"> · {{ c.files.map((f) => f.name).join(", ") }}</small></span>
          <span class="card-review-queue__acts">
            <button type="button" data-test="card-queued-edit" @click="edit(i, c.text, c.files)">{{ t("card.queue.modify") }}</button>
            <button type="button" :aria-label="t('card.queue.discardLabel')" data-test="card-queued-discard" @click="emit('discard', i)">{{ t("card.queue.discard") }}</button>
          </span>
        </template>
      </li>
    </ul>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-unplug">{{ failure }}</BaseNotice>
    <slot name="finish">
      <button type="button" class="card-composer__go" :disabled="!queue.length || sending" data-test="card-queue-send" @click="emit('send')">{{ sending ? t("card.queue.sending") : t("card.queue.send") }}</button>
    </slot>
    <slot name="publish" />
  </section>
</template>
