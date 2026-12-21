<script setup lang="ts">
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
