<script setup lang="ts">
// the caller gives it its `data-test`
</script>

<template>
  <div class="agent-skeleton" aria-busy="true">
    <span v-for="n in 3" :key="n" class="agent-skeleton__line" />
  </div>
</template>
