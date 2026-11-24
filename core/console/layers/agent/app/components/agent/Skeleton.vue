<script setup lang="ts">
// A list or a table while it is read: three still lines in its place, announced as busy. The caller gives it its `data-test`.
</script>

<template>
  <div class="agent-skeleton" aria-busy="true">
    <span v-for="n in 3" :key="n" class="agent-skeleton__line" />
  </div>
</template>
