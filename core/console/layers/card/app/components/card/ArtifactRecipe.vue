<script setup lang="ts">
// Where an artifact comes from when a recipe made it (ADR 0099): the recipe as the board names it now, the job that ran it (a link to the
// queue) and the commit read. Presenter.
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
