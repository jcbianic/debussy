<script setup lang="ts">
// The name that heads a cartouche of the curtain: the instance's, in pixels or (too long, or a letter the font lacks) in text; none: the word « debussy ».
// Presenter. What it draws with v-html is `nameHtml`'s: a path made of numbers, or text escaped; never what was kept.

defineProps<{ name?: string | null }>();
</script>

<template>
  <!-- eslint-disable-next-line vue/no-v-html -- our own drawing: numbers of a path, or escaped text (utils/curtain.ts) -->
  <span class="curtain__head" v-html="nameHtml(name)" />
</template>
