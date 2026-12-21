<script setup lang="ts">
defineProps<{ lines: readonly string[] }>();
</script>

<template>
  <pre class="diff mono"><span v-for="(l, i) in lines" :key="i" :data-kind="diffKind(l)">{{ l || " " }}
</span></pre>
</template>
