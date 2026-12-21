<script setup lang="ts">
import type { InstanceShortcuts } from "../../utils/instance";

defineProps<{ shortcuts: InstanceShortcuts | null }>();
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <section class="instance-panel" data-test="instance-shortcuts">
    <header class="instance-panel__head"><h2>{{ t("instance.shortcutsTitle") }}</h2></header>
    <p class="instance-panel__text" data-test="instance-shortcuts-said">{{ instanceShortcutsSaid(shortcuts, tongue) }}</p>
    <div class="instance-panel__acts">
      <UButton :to="SHORTCUTS_PAGE.to" :icon="SHORTCUTS_PAGE.icon" color="neutral" variant="outline" :label="t('instance.shortcut.see')" data-test="instance-shortcuts-link" />
    </div>
  </section>
</template>
