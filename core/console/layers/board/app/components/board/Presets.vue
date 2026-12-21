<script setup lang="ts">
import type { BoardPreset } from "../../utils/boards";

defineProps<{ presets: BoardPreset[]; current: string; modified: boolean; busy: boolean }>();
defineEmits<{ apply: [id: string] }>();
const { t } = useI18n();
</script>

<template>
  <span v-if="presets.length" class="board-presets" role="group" :aria-label="t('board.presets.label')" data-test="board-presets">
    <UButton
      v-for="p in presets" :key="p.id" :label="p.label" color="neutral" size="xs" :variant="p.id === current ? 'solid' : 'outline'"
      :aria-pressed="p.id === current" :disabled="busy" :data-test="`board-preset-${p.id}`" @click="$emit('apply', p.id)"
    />
    <span v-if="current && modified" class="board-presets__modified" data-test="board-presets-modified">{{ t('board.presets.modified') }}</span>
  </span>
</template>
