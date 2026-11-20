<script setup lang="ts">
// A board's presets, the named sets of pace its file declares (ADR 0053), on the board itself: a button each, the last one applied
// pressed and said modified when a setting it names has moved since (the brick computes it, the view says it). Presenter: it emits
// the preset asked; the page applies it (useBoard).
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
