<script setup lang="ts">
// The day shown (card 671): the one before, the one after, or any by its date.
const props = defineProps<{ day: string; today: string }>();
const emit = defineEmits<{ day: [day: string] }>();
const { t } = useI18n();
const step = (by: number) => emit("day", new Date(Date.parse(`${props.day}T12:00:00Z`) + by * 86_400_000).toISOString().slice(0, 10));
const chosen = (e: Event) => { const { value } = e.target as HTMLInputElement; if (value) emit("day", value); };
</script>

<template>
  <div class="day-pick">
    <button type="button" :aria-label="t('board.network.day.before')" @click="step(-1)"><UIcon name="i-lucide-chevron-left" class="icon-m" /></button>
    <input type="date" :value="day" :max="today" :aria-label="t('board.network.day.label')" @change="chosen">
    <button type="button" :disabled="day >= today" :aria-label="t('board.network.day.after')" @click="step(1)"><UIcon name="i-lucide-chevron-right" class="icon-m" /></button>
  </div>
</template>
