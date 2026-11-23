<script setup lang="ts">
// A card's feedback buffer, « Retours en attente (n) »: what the Director commented on its artifacts and has not sent, grouped by artifact version with its quote (the first line aimed at), each item
// opening where it was made (`open`), taken back (`discard`) or reworded (`amend`), marked when its version is not the latest, its file pruned, its artifact gone (these two are not sent) or its files lost; and the one button that sends
// them all as one batch to whom it is for (`to`). What the gateway refused is said under it, the buffer kept. Nothing is sent by itself.
import type { CardFeedbackGroup, CardFeedbackItem } from "../../utils/cards";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{ groups: readonly CardFeedbackGroup[]; to: string; sending?: boolean; failure?: string }>();
const emit = defineEmits<{ send: []; discard: [index: number]; amend: [index: number, text: string, files: File[]]; open: [group: CardFeedbackGroup, item: CardFeedbackItem] }>();
const editing = ref<number | null>(null);
const draft = ref("");
const attached = ref<File[]>([]);
const total = computed(() => props.groups.reduce((n, g) => n + g.rows.length, 0));
const sendable = computed(() => props.groups.reduce((n, g) => n + g.rows.filter((r) => r.sendable).length, 0));
function edit(i: number, item: CardFeedbackItem) { editing.value = i; draft.value = item.text; attached.value = item.files ?? []; }
function save(i: number) {
  const text = draft.value.trim();
  if (text) emit("amend", i, text, attached.value);
  editing.value = null;
}
const markText = (mark: string, g: CardFeedbackGroup) => (mark === "newer" ? t("card.feedback.newer", { n: g.version }) : tongue.value.label(CARD_FEEDBACK_MARKS[mark]!));
</script>

<template>
  <section class="card-review-queue card-buffer" :aria-label="t('card.feedback.label')" data-test="card-buffer">
    <p v-if="!total" class="card-review-queue__none" data-test="card-buffer-none">{{ t("card.feedback.none") }}</p>
    <section v-for="g in groups" :key="`${g.type}:${g.version}:${g.rows[0]?.marks.includes('gone')}`" class="card-buffer__group" data-test="card-buffer-group">
      <h4>{{ t("card.feedback.group", { label: g.label, n: g.version }) }}</h4>
      <ul role="list">
        <li v-for="r in g.rows" :key="r.index" :data-sendable="r.sendable || undefined" data-test="card-buffered">
          <template v-if="editing === r.index">
            <BaseComposer v-model="draft" v-model:files="attached" surface="review-line" mode="form" :aria-label="t('card.queue.edit')" @keydown.esc="editing = null" @submit="save(r.index)" />
            <span class="card-review-queue__acts"><button type="button" data-test="card-buffered-save" @click="save(r.index)">{{ t("card.queue.save") }}</button><button type="button" @click="editing = null">{{ t("card.cancel") }}</button></span>
          </template>
          <template v-else>
            <button v-if="r.item.quote" type="button" class="card-buffer__quote mono" data-test="card-buffered-quote" @click="emit('open', g, r.item)">{{ t("card.feedback.atLineQuote", { line: cardSpanText({ line: r.item.line ?? 0, end_line: r.item.end_line }), quote: r.item.quote }) }}</button>
            <button v-else-if="r.item.line" type="button" class="card-buffer__quote mono" data-test="card-buffered-quote" @click="emit('open', g, r.item)">{{ t("card.feedback.atLine", { line: cardSpanText({ line: r.item.line, end_line: r.item.end_line }) }) }}</button>
            <button v-else type="button" class="card-buffer__quote" data-test="card-buffered-quote" @click="emit('open', g, r.item)">{{ r.item.box ? t("card.feedback.box", { box: r.item.box }) : t("card.feedback.whole") }}</button>
            <span>{{ r.item.validated ? t("card.captures.validated") + (r.item.text ? " · " : "") : "" }}{{ r.item.text }}<small v-if="r.item.attached?.length" data-test="card-buffered-files"> · {{ r.item.attached.join(", ") }}</small></span>
            <span v-if="r.marks.length" class="card-buffer__marks"><em v-for="m in r.marks" :key="m" :data-mark="m" data-test="card-buffered-mark">{{ markText(m, g) }}</em></span>
            <span class="card-review-queue__acts">
              <button type="button" data-test="card-buffered-edit" @click="edit(r.index, r.item)">{{ t("card.queue.modify") }}</button>
              <button type="button" :aria-label="t('card.queue.discardLabel')" data-test="card-buffered-discard" @click="emit('discard', r.index)">{{ t("card.queue.discard") }}</button>
            </span>
          </template>
        </li>
      </ul>
    </section>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-unplug">{{ failure }}</BaseNotice>
    <button type="button" class="card-composer__go" :disabled="!sendable || sending" data-test="card-buffer-send" @click="emit('send')">{{ sending ? t("card.queue.sending") : to ? t("card.feedback.send", { n: sendable, to }) : t("card.feedback.sendNobody", { n: sendable }) }}</button>
  </section>
</template>
