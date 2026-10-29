<script setup lang="ts">
// Carte du panneau de contrôle : un titre, une ligne qui dit à quelle question elle répond, le contenu.
defineProps<{ title: string; hint?: string }>();
</script>

<template>
  <section class="card" :aria-label="title">
    <header><h2>{{ title }}</h2><p v-if="hint">{{ hint }}</p><div v-if="$slots.aside" class="aside"><slot name="aside" /></div></header>
    <slot />
  </section>
</template>

<style scoped>
.card { min-width: 0; padding: 16px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); display: flex; flex-direction: column; gap: 12px; }
header { display: flex; align-items: baseline; flex-wrap: wrap; gap: 4px 14px; }
h2 { margin: 0; font: 600 12px/1.2 var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink2); }
p { margin: 0; font-size: 12.5px; color: var(--sk-ink3); flex: 1 1 220px; min-width: 0; }
.aside { margin-left: auto; }
</style>
