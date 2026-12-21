<script setup lang="ts">
// Where a recipe-made artifact comes from (ADR 0099). Presenter.
defineProps<{ recipeLabel: string; job: number; commit: string }>();
</script>

<template>
  <p class="card-recipe" data-test="artifact-recipe">
    <i18n-t keypath="card.recipe.by" tag="span">
      <template #recipe>{{ recipeLabel }}</template>
      <template #job><NuxtLink :to="cardJobPath(job)" class="mono" data-test="artifact-recipe-job">{{ job }}</NuxtLink></template>
      <template #commit><span class="mono">{{ commit.slice(0, 7) }}</span></template>
    </i18n-t>
  </p>
</template>
