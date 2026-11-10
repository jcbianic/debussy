<script setup lang="ts">
// What a lane covers, in words (its brief): drawn as Markdown, or said empty (a lane may start with no card and no brief). Presenter.
defineProps<{ brief: string }>();
</script>

<template>
  <section class="lane-section" data-test="lane-brief">
    <h2>Ce qu'elle couvre</h2>
    <BaseMarkdown v-if="brief.trim()" :text="brief" class="lane-brief" />
    <BaseEmpty v-else data-test="lane-brief-none">Elle n'a pas encore de brief.</BaseEmpty>
  </section>
</template>
