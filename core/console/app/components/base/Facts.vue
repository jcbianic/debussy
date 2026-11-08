<script setup lang="ts">
// Des faits : une étiquette, une valeur (en chasse fixe si `mono`). Une valeur vide se montre « — ».
defineProps<{ facts: readonly { label: string; value: string | number; mono?: boolean }[] }>();
</script>

<template>
  <dl class="facts">
    <template v-for="f in facts" :key="f.label"><dt>{{ f.label }}</dt><dd :class="{ mono: f.mono }">{{ f.value === "" ? "—" : f.value }}</dd></template>
  </dl>
</template>
