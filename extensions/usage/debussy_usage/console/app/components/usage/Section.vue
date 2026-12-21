<script setup lang="ts">
defineProps<{ title: string }>();
</script>

<template>
  <section class="usage-sec">
    <div class="usage-sec__head">
      <h2 class="usage-sec__title">{{ title }}</h2>
      <span v-if="$slots.figure" class="usage-sec__fig"><slot name="figure" /></span>
    </div>
    <slot />
    <div v-if="$slots.legend" class="usage-legend"><slot name="legend" /></div>
  </section>
</template>
