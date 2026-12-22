<script setup lang="ts">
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
