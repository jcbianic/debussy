<script setup lang="ts">
// A diff, line by line: the addition, the removal, the hunk header and the context each have their tint (data-kind).
defineProps<{ lines: readonly string[] }>();
</script>

<template>
  <pre class="diff mono"><span v-for="(l, i) in lines" :key="i" :data-kind="diffKind(l)">{{ l || " " }}
</span></pre>
</template>
