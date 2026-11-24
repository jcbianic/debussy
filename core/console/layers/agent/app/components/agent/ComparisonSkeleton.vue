<script setup lang="ts">
// The comparison while it is read: three still lines in place of its table, announced as busy.
</script>

<template>
  <div class="agent-skeleton" aria-busy="true" data-test="agent-comparison-skeleton">
    <span v-for="n in 3" :key="n" class="agent-skeleton__line" />
  </div>
</template>
