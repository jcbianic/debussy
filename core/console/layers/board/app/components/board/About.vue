<script setup lang="ts">
// A small « ? » beside a board's title that opens its description in a popover; nothing when the board has none. Presenter.
defineProps<{ text: string }>();
const { t } = useI18n();
</script>

<template>
  <UPopover v-if="text" :content="{ side: 'bottom', align: 'start' }">
    <UButton icon="i-lucide-circle-help" color="neutral" variant="ghost" size="xs" :aria-label="t('board.about.label')" :title="t('board.about.label')" data-test="board-about" />
    <template #content><div class="board-about"><BoardDescription :text="text" /></div></template>
  </UPopover>
</template>
