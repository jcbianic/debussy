<script setup lang="ts">
// Drawn near the field being typed in; a pointer down does not take its focus, or the field would be lost before the click lands.
const { t } = useI18n();
const field = useActiveField();
const place = computed(() => {
  const box = field.value?.getBoundingClientRect();
  return box ? { top: `${box.top + 4}px`, left: `${box.right - 28}px` } : undefined;
});
</script>

<template>
  <button v-if="place" type="button" class="probe-button" :style="place" data-test="probe-button" :aria-label="t('probe.write')"
          @pointerdown.prevent @click="field && writeField(field, 'sonde')">
    ✎
  </button>
</template>
