<script setup lang="ts">
// Facts: a label, a value (in a fixed-width font if `mono`). An empty value shows as « — ».
defineProps<{ facts: readonly { label: string; value: string | number; mono?: boolean }[] }>();
</script>

<template>
  <dl class="facts">
    <template v-for="f in facts" :key="f.label"><dt>{{ f.label }}</dt><dd :class="{ mono: f.mono }">{{ f.value === "" ? "—" : f.value }}</dd></template>
  </dl>
</template>
