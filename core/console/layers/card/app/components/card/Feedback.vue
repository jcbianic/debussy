<script setup lang="ts">
// A card's feedback buffer, its review in waiting: what the Director commented on its artifacts and has not sent, grouped by artifact version,
// each comment drawn as its thread is in the text (« En attente », its menu to edit it in place or delete it: `amend`, `discard`), under where it
// was made (the lines and the first of them quoted, a box, the whole), which opens it there (`open`); marked when its version is not the latest,
// its file pruned, its artifact gone (these two are not sent) or its files lost. At its foot, « Terminer la revue (n) » (CardReviewFinish), whose
// popover sends them all as one batch with a summary if one is written (`send`) to whom it is for (`to`), drawn only once something waits (the
// empty buffer says how to fill it). What the gateway refused is said in the popover, the buffer kept. Nothing is sent by itself.
import type { CardFeedbackGroup, CardFeedbackItem } from "../../utils/cards";
import type { Voice } from "~/utils/persona";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{ groups: readonly CardFeedbackGroup[]; to: string; who?: Voice; sending?: boolean; failure?: string }>();
const emit = defineEmits<{ send: [summary: string]; discard: [index: number]; amend: [index: number, text: string, files?: File[]]; open: [group: CardFeedbackGroup, item: CardFeedbackItem] }>();
const total = computed(() => props.groups.reduce((n, g) => n + g.rows.length, 0));
const sendable = computed(() => props.groups.reduce((n, g) => n + g.rows.filter((r) => r.sendable).length, 0));
const markText = (mark: string, g: CardFeedbackGroup) => (mark === "newer" ? t("card.feedback.newer", { n: g.version }) : tongue.value.label(CARD_FEEDBACK_MARKS[mark]!));
const where = (item: CardFeedbackItem) => (item.line ? t("card.feedback.atLine", { line: cardSpanText({ line: item.line, end_line: item.end_line }) }) : item.box ? t("card.feedback.box", { box: item.box }) : t("card.feedback.whole"));
</script>

<template>
  <section class="card-buffer" :aria-label="t('card.feedback.label')" :data-filled="total || undefined" data-test="card-buffer">
    <p v-if="!total" class="card-buffer__none" data-test="card-buffer-none"><UIcon name="i-lucide-message-square-plus" class="icon-s" /><span>{{ t("card.feedback.none") }}</span></p>
    <section v-for="g in groups" :key="`${g.type}:${g.version}:${g.rows[0]?.marks.includes('gone')}`" class="card-buffer__group" data-test="card-buffer-group">
      <header class="card-buffer__head"><UIcon name="i-lucide-file-text" class="icon-s" /><h4>{{ t("card.feedback.group", { label: g.label, n: g.version }) }}</h4><b class="num">{{ g.rows.length }}</b></header>
      <CardReviewNote
        v-for="r in g.rows" :key="r.index" :who="who ?? directorVoice(null)" :text="r.item.text" :validated="r.item.mark === 'conform'" pending :files="r.item.attached" :data-sendable="r.sendable || undefined" data-test="card-buffered"
        @amend="(text, files) => emit('amend', r.index, text, files)" @discard="emit('discard', r.index)"
      >
        <template #context>
          <button type="button" class="card-buffer__quote" :title="t('card.feedback.goTo')" data-test="card-buffered-quote" @click="emit('open', g, r.item)">
            <span class="card-buffer__at">{{ where(r.item) }}</span>
            <q v-if="r.item.line && r.item.quote" class="mono">{{ r.item.quote }}</q>
          </button>
          <span v-if="r.marks.length" class="card-buffer__marks"><em v-for="m in r.marks" :key="m" :data-mark="m" data-test="card-buffered-mark">{{ markText(m, g) }}</em></span>
        </template>
      </CardReviewNote>
    </section>
    <CardReviewFinish v-if="total" :count="sendable" :to="to" :sending="sending" :failure="failure" block @send="(summary) => emit('send', summary)" />
  </section>
</template>
