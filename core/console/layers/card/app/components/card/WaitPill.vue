<script setup lang="ts">
// In the header (card 641): the first card still waited for and how many more; on a phone the panel that says them all is closed.
import type { CardDetail } from "../../utils/cards";

const props = defineProps<{ blockers: CardDetail["blocked_by"] }>();
defineEmits<{ open: [] }>();
const { t } = useI18n();
const waited = computed(() => props.blockers.filter((c) => c.tone !== "arrived"));
const said = computed(() => t("card.deps.waitsFor", { cards: waited.value.map((c) => `${c.id} (${c.archived ? t("card.deps.archived") : c.label})`).join(", ") }));
</script>

<template>
  <button v-if="waited.length" type="button" class="dep" :data-tone="waited[0]!.tone" :title="said" :aria-label="said" data-test="card-wait-pill" @click="$emit('open')">
    <UIcon name="i-lucide-lock" class="icon-s" /><b>{{ waited[0]!.id }}{{ waited.length > 1 ? ` +${waited.length - 1}` : "" }}</b>
  </button>
</template>
