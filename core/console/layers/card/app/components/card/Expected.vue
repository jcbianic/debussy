<script setup lang="ts">
// The answer a card awaits, in one line at the foot of its page, where its decisions are held back until it is given: the Director chooses first.
import type { CardShelf, CardView } from "../../utils/cards";

const { t } = useI18n();
withDefaults(defineProps<{ shelves: readonly Pick<CardShelf, "type" | "label" | "open">[]; card: Pick<CardView, "id" | "state" | "state_label">; other?: string; boardIcon?: string; boardName?: string }>(), { other: "", boardIcon: "", boardName: "" });
const emit = defineEmits<{ open: [type: string] }>();
</script>

<template>
  <section class="card-ask card-expected" :aria-label="t('card.expected.label')" data-test="card-expected">
    <div class="card-ask__pills">
      <span v-if="boardName || boardIcon" class="card-ask__pill" data-test="card-expected-board"><UIcon v-if="boardIcon" :name="cardBoardIcon(boardIcon)" />{{ boardName }}</span>
      <span class="card-ask__pill num" data-test="card-expected-id">{{ t("card.page.number", { id: card.id }) }}</span>
      <span v-if="card.state" class="card-ask__pill card-ask__pill--state" :title="card.state" data-test="card-expected-state">{{ card.state_label || card.state }}</span>
      <span v-for="s in shelves" :key="s.type" class="card-decision-title" :data-expected="s.type">
        <UIcon name="i-lucide-message-circle-question" />
        <b>{{ other ? t("card.expected.labelOther", { name: other }) : t("card.expected.label") }}</b>
        <small>{{ t("card.expected.ask", { label: s.label, open: t("card.questions.open", { n: s.open }) }) }}</small>
        <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-arrow-right" :label="other ? t('card.rail.look') : t('card.rail.answer')" :data-test="`card-expected-open-${s.type}`" @click="emit('open', s.type)" />
      </span>
    </div>
  </section>
</template>
