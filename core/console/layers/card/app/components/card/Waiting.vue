<script setup lang="ts">
// Drawn when a question of the handler waits and the conversation is not what the Director is reading. A line a session answers is not theirs: it is not counted. `other`: the name of the Director it waits for, when they are not its reader (UX 98).
import type { CardWaitingLine } from "../../utils/cards";

const { t } = useI18n();
const props = defineProps<{ lines: readonly CardWaitingLine[]; other?: string }>();
const emit = defineEmits<{ open: [] }>();
const n = computed(() => props.lines.filter((l) => l.answerable.length).length);
</script>

<template>
  <section v-if="n" class="card-refer" :aria-label="t('card.asks.label')" data-test="card-waiting">
    <UIcon name="i-lucide-message-circle-question" />
    <b>{{ other ? t("card.asks.referOther", { n, name: other }) : t("card.asks.refer", { n }) }}</b>
    <UButton size="xs" color="primary" icon="i-lucide-arrow-right" :label="t('card.asks.open')" data-test="card-waiting-open" @click="emit('open')" />
  </section>
</template>
