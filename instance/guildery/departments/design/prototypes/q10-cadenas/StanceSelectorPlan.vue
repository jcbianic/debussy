
<script setup lang="ts">
import { READING_STANCE_ORDER, type ReadingStance } from '~~/types/reading-stance'
import { READING_STANCE_ICON } from '~/utils/coach/readingStanceIcon'
const props = defineProps<{ modelValue: ReadingStance, availableStances: ReadingStance[] }>()
const emit = defineEmits<{ 'update:modelValue': [stance: ReadingStance] }>()
const { t } = useI18n()
const items = computed(() => READING_STANCE_ORDER.map(stance => ({
  value: stance, label: t(`coach.readingStance.stances.${stance}.label`), icon: READING_STANCE_ICON[stance],
  disabled: !props.availableStances.includes(stance),
})))
function handleSelect(v: unknown) { if (v !== props.modelValue) emit('update:modelValue', v as ReadingStance) }
</script>
<template>
  <div class="space-y-1.5" data-testid="coach-reading-stance-selector">
    <div class="flex items-center gap-1"><span class="type-caption font-medium text-muted">{{ t('coach.readingStance.label') }}</span></div>
    <URadioGroup :model-value="modelValue" :items="items" value-key="value" orientation="horizontal" variant="card" size="xs" indicator="hidden"
      :ui="{ fieldset: 'flex-wrap gap-1.5', item: 'px-2.5 py-1.5' }" @update:model-value="handleSelect">
      <template #label="{ item }">
        <span class="inline-flex items-center gap-1.5" :data-testid="`coach-reading-stance-option-${item.value}`">
          <UIcon :name="item.icon" class="size-3.5 shrink-0" />
          <span class="type-caption font-medium">{{ item.label }}</span>
          <CoachInfoPopover v-if="item.disabled" icon="i-lucide-lock" :body="t('coach.readingStance.locked')" :trigger-label="t('coach.readingStance.locked')"
            trigger-class="tap-target -my-3 -ml-1.5 sm:m-0 sm:min-h-0 sm:min-w-0 sm:p-0.5" data-hit />
        </span>
      </template>
    </URadioGroup>
  </div>
</template>
