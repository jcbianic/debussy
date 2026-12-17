<script setup lang="ts">
// The « Artefacts en tête » panel of the Instance page (card 556): the instance's `[artifacts] first` as written, one of three states: the
// numbered list, none (each card keeps its course's order, and where to declare), or why the list does not read (it is then ignored whole).
const { artifacts } = useInstanceArtifacts();
const { t } = useI18n();
</script>

<template>
  <section class="instance-panel" data-test="instance-artifacts">
    <header class="instance-panel__head"><h2>{{ t("instance.artifacts.title") }}</h2></header>
    <p v-if="artifacts?.problem" class="instance-panel__hint" data-tone="bad" data-test="instance-artifacts-problem">{{ artifacts.problem }}</p>
    <template v-else-if="artifacts?.first.length">
      <ol class="instance-panel__list" data-test="instance-artifacts-list">
        <li v-for="id in artifacts.first" :key="id" data-test="instance-artifacts-item">{{ id }}</li>
      </ol>
      <p class="instance-panel__hint">{{ t("instance.artifacts.hint") }}</p>
    </template>
    <p v-else class="instance-panel__text" data-test="instance-artifacts-none">{{ t("instance.artifacts.none") }}</p>
  </section>
</template>
