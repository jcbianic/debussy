<script setup lang="ts">
// The frame of the page to come, drawn over the page left while the next one reads (useArrival): its name, and the ground of a page, still. Presenter.
defineProps<{ name: string }>();
const { t } = useI18n();
</script>

<template>
  <div class="arrival" data-test="arrival">
    <div class="arrival__page">
      <p class="arrival__name" role="status"><span class="arrival__said">{{ t('shell.arrival') }}</span> {{ name }}</p>
      <div class="arrival__lines" aria-hidden="true"><i /><i /><i /></div>
    </div>
  </div>
</template>
