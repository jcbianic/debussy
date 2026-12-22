<script setup lang="ts">
import type { BoardStateLine } from "../../utils/boards";

const props = defineProps<{ state: { id: string; label: string }; line: BoardStateLine | undefined; busy: boolean }>();
defineEmits<{ capacity: [state: string, value: number]; pause: [state: string, paused: boolean] }>();
const { t } = useI18n();
const tongue = useTongue();
const capacity = computed(() => props.line?.capacity ?? 0);
const paused = computed(() => props.line?.paused ?? false);
</script>

<template>
  <UPopover :content="{ side: 'bottom', align: 'end' }">
    <button type="button" class="column-limit" :data-paused="paused || undefined" :aria-label="t('board.limit.settings', { state: state.label, line: boardStateLineText(line, tongue) })" :data-test="`column-limit-${state.id}`">
      <UIcon v-if="paused" name="i-lucide-pause" class="icon-s" data-test="column-limit-paused" />
      <UIcon v-else-if="!line" name="i-lucide-gauge" class="icon-s" />
      <span v-if="line" class="num" data-test="column-limit-chip">{{ boardStateChip(line) }}</span>
    </button>
    <template #content>
      <div class="column-limit-pop" data-test="column-limit-pop">
        <p class="column-limit-pop__text num" data-test="column-limit-text">{{ t('board.limit.line', { state: state.label, line: boardStateLineText(line, tongue) }) }}</p>
        <div class="column-limit-pop__row">
          <span :id="`column-limit-label-${state.id}`">{{ t('board.limit.perTime') }}</span>
          <span class="column-limit-pop__step" role="group" :aria-labelledby="`column-limit-label-${state.id}`">
            <UButton icon="i-lucide-minus" color="neutral" variant="outline" size="xs" :aria-label="t('board.limit.less')" :disabled="busy || !capacity" data-test="column-limit-less" @click="$emit('capacity', state.id, capacity - 1)" />
            <b class="num" data-test="column-limit-value">{{ capacity || "∞" }}</b>
            <UButton icon="i-lucide-plus" color="neutral" variant="outline" size="xs" :aria-label="t('board.limit.more')" :disabled="busy" data-test="column-limit-more" @click="$emit('capacity', state.id, capacity + 1)" />
          </span>
        </div>
        <UButton :icon="paused ? 'i-lucide-play' : 'i-lucide-pause'" :label="paused ? t('board.limit.resume') : t('board.limit.pause')" color="neutral" :variant="paused ? 'solid' : 'outline'" size="sm" :aria-pressed="paused" :disabled="busy" data-test="column-limit-pause" @click="$emit('pause', state.id, !paused)" />
        <p class="column-limit-pop__hint">{{ t('board.limit.hint') }}</p>
      </div>
    </template>
  </UPopover>
</template>
