<script setup lang="ts">
// The answer a card awaits, in one line at the foot of its page, where its decisions are held back until it is given: the card's
// board, its number, its state, then which artifact asks and how many questions are open, and a button that opens it. No decision, no
// note: the Director chooses first, and the verdict comes after. The page computes what is open; this draws it and asks to open it.
import type { CardShelf, CardView } from "../../utils/cards";

const { t } = useI18n();
withDefaults(defineProps<{ shelves: readonly Pick<CardShelf, "type" | "label" | "open">[]; card: Pick<CardView, "id" | "state">; boardIcon?: string; boardName?: string }>(), { boardIcon: "", boardName: "" });
const emit = defineEmits<{ open: [type: string] }>();
</script>

<template>
  <section class="card-ask card-expected" :aria-label="t('card.expected.label')" data-test="card-expected">
    <div class="card-ask__pills">
      <span v-if="boardName || boardIcon" class="card-ask__pill" data-test="card-expected-board"><UIcon v-if="boardIcon" :name="cardBoardIcon(boardIcon)" />{{ boardName }}</span>
      <span class="card-ask__pill num" data-test="card-expected-id">{{ t("card.page.number", { id: card.id }) }}</span>
      <span v-if="card.state" class="card-ask__pill card-ask__pill--state" data-test="card-expected-state">{{ card.state }}</span>
      <span v-for="s in shelves" :key="s.type" class="card-decision-title" :data-expected="s.type">
        <UIcon name="i-lucide-message-circle-question" />
        <b>{{ t("card.expected.label") }}</b>
        <small>{{ t("card.expected.ask", { label: s.label, open: t("card.questions.open", { n: s.open }) }) }}</small>
        <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-arrow-right" :label="t('card.rail.answer')" :data-test="`card-expected-open-${s.type}`" @click="emit('open', s.type)" />
      </span>
    </div>
  </section>
</template>
