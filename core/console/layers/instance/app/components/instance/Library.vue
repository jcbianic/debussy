<script setup lang="ts">
const { t } = useI18n();
</script>

<template>
  <section class="instance-panel instance-panel--wide" data-test="instance-library">
    <header class="instance-panel__head"><h2>{{ t("instance.library.title") }}</h2></header>
    <p class="instance-panel__text">{{ t("instance.library.text") }}</p>
    <div class="instance-panel__acts"><UButton to="/library" icon="i-lucide-library" color="neutral" variant="outline" :label="t('instance.library.link')" data-test="instance-library-link" /></div>
  </section>
</template>
