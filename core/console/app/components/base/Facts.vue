<script setup lang="ts">
defineProps<{ facts: readonly { label: string; value: string | number; mono?: boolean; tone?: "warn" }[] }>();
</script>

<template>
  <dl class="facts">
    <template v-for="f in facts" :key="f.label"><dt>{{ f.label }}</dt><dd :class="{ mono: f.mono }" :data-tone="f.tone">{{ f.value === "" ? "—" : f.value }}</dd></template>
  </dl>
</template>
