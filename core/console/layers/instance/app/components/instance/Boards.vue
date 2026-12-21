<script setup lang="ts">
const { t } = useI18n();
</script>

<template>
  <section class="instance-panel instance-panel--wide" data-test="instance-boards">
    <header class="instance-panel__head"><h2>{{ t("instance.boards.title") }}</h2></header>
    <i18n-t keypath="instance.boards.text" tag="p" class="instance-panel__text"><template #file><code>{{ BOARD_FILE }}</code></template></i18n-t>
    <div class="instance-panel__acts"><UButton to="/instance/boards" icon="i-lucide-kanban" color="neutral" variant="outline" :label="t('instance.boards.link')" data-test="instance-boards-link" /></div>
  </section>
</template>
