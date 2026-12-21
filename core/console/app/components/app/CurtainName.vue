<script setup lang="ts">

defineProps<{ name?: string | null }>();
</script>

<template>
  <!-- eslint-disable-next-line vue/no-v-html -- our own drawing: numbers of a path, or escaped text (utils/curtain.ts) -->
  <span class="curtain__head" v-html="nameHtml(name)" />
</template>
