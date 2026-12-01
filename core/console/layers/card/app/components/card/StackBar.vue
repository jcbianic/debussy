<script setup lang="ts">
// A stacked bar and its legend: a part a width (`grow`), a title on each, the figure of each beside its name. The shape of the cost's
// and of the time's; the parts are told by the caller, which adds nothing up here.
defineProps<{ parts: { part: string; label: string; value: string; grow: number; title: string }[]; aria: string; name: string }>();
</script>

<template>
  <div class="rail-bar" role="img" :aria-label="aria">
    <i v-for="p in parts" :key="p.part" :data-part="p.part" :style="{ flexGrow: p.grow }" :title="p.title" :data-test="`${name}-part`" />
  </div>
  <ul class="rail-legend">
    <li v-for="p in parts" :key="p.part"><i :data-part="p.part" />{{ p.label }} <b class="num">{{ p.value }}</b></li>
  </ul>
</template>
