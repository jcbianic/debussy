<script setup lang="ts">
// The keyboard on the Instance page: what the instance chooses of the console's shortcuts, in a line, and their page, where they are seen
// and edited.
import type { InstanceShortcuts } from "../../utils/instance";

defineProps<{ shortcuts: InstanceShortcuts | null }>();
</script>

<template>
  <section class="instance-panel" data-test="instance-shortcuts">
    <header class="instance-panel__head"><h2>Raccourcis clavier</h2></header>
    <p class="instance-panel__text" data-test="instance-shortcuts-said">{{ instanceShortcutsSaid(shortcuts) }}</p>
    <div class="instance-panel__acts">
      <UButton :to="SHORTCUTS_PAGE.to" :icon="SHORTCUTS_PAGE.icon" color="neutral" variant="outline" label="Voir et modifier" data-test="instance-shortcuts-link" />
    </div>
  </section>
</template>
