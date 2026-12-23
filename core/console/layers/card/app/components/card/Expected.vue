<script setup lang="ts">
// The answer a card awaits, in one line at the foot of its page, where its decisions are held back until it is given: the Director chooses first. Its board, its number and its state are the header's.
import type { CardShelf } from "../../utils/cards";

const { t } = useI18n();
withDefaults(defineProps<{ shelves: readonly Pick<CardShelf, "type" | "label" | "open">[]; other?: string }>(), { other: "" });
const emit = defineEmits<{ open: [type: string] }>();
</script>

<template>
  <section class="card-ask card-expected" :aria-label="t('card.expected.title')" data-test="card-expected">
    <p v-for="s in shelves" :key="s.type" class="card-expected__line" :data-expected="s.type">
      <UIcon name="i-lucide-message-circle-question" class="icon-m" />
      <span class="card-expected__text"><b>{{ other ? t("card.expected.labelOther", { name: other }) : t("card.expected.label") }}</b> {{ t("card.expected.ask", { label: s.label, open: t("card.questions.open", { n: s.open }) }) }}</span>
      <UButton size="sm" :color="other ? 'neutral' : 'primary'" :variant="other ? 'outline' : 'solid'" trailing-icon="i-lucide-arrow-right" :label="other ? t('card.rail.look') : t('card.rail.answer')" :data-test="`card-expected-open-${s.type}`" @click="emit('open', s.type)" />
    </p>
  </section>
</template>
