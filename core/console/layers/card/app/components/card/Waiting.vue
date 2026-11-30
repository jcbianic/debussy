<script setup lang="ts">
// The foot of a card's page, when a question of its handler waits for the Director and the conversation is not what he is reading: one line,
// « Une question vous attend · Répondre » (counted when there are several), and the button asks to open the conversation, where the
// question is a bubble and the field answers it (CardTalkAsks). A line a session answers is not his: it is not counted.
import type { CardWaitingLine } from "../../utils/cards";

const { t } = useI18n();
const props = defineProps<{ lines: readonly CardWaitingLine[] }>();
const emit = defineEmits<{ open: [] }>();
const n = computed(() => props.lines.filter((l) => l.answerable.length).length);
</script>

<template>
  <section v-if="n" class="card-refer" :aria-label="t('card.asks.label')" data-test="card-waiting">
    <UIcon name="i-lucide-message-circle-question" />
    <b>{{ t("card.asks.refer", { n }) }}</b>
    <UButton size="xs" color="primary" icon="i-lucide-arrow-right" :label="t('card.asks.open')" data-test="card-waiting-open" @click="emit('open')" />
  </section>
</template>
