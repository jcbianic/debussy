<script setup lang="ts">
// Les derniers pas du run : leur genre et leur texte, une ligne chacun.
defineProps<{ steps: StepView[] }>();
</script>

<template>
  <section v-if="steps.length" class="page-section">
    <h2 class="section-title">Derniers pas</h2>
    <ul class="sess-steps" data-test="steps" role="list"><li v-for="(s, i) in steps" :key="i"><code>{{ s.kind }}</code>{{ s.text }}</li></ul>
  </section>
</template>
