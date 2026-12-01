<script setup lang="ts">
// A section of the usage page: its title, its total beside it (the `figure` slot), its drawing, and below it its legend (the `legend` slot, drawn
// only when there is one). Presenter.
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
