<script setup lang="ts">
defineProps<{ tiles: readonly { label: string; value: string | number; wide?: boolean }[] }>();
</script>

<template>
  <dl class="tiles">
    <div v-for="t in tiles" :key="t.label" :data-wide="t.wide || undefined"><dt>{{ t.label }}</dt><dd class="num">{{ t.value }}</dd></div>
  </dl>
</template>
