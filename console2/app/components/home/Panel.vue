<script setup lang="ts">
// Une section de l'Accueil : un titre de section relié à son contenu (aria-labelledby). `plain` : sans cadre (colonne principale).
defineProps<{ id: string; title: string; n?: number | string; plain?: boolean }>();
</script>

<template>
  <section class="panel" :class="{ plain }" :aria-labelledby="`${id}-h`">
    <h2 :id="`${id}-h`" class="sec-h">{{ title }}<span v-if="n !== undefined" class="n">{{ n }}</span></h2>
    <slot />
  </section>
</template>

<style scoped>
.panel { padding: 12px 14px 14px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); min-width: 0; }
html[data-skin="partition"] .panel { background: transparent; border: 0; border-top: 1px solid var(--sk-line); border-radius: 0; padding: 12px 2px 14px; }
.panel.plain { padding: 0; background: none; border: 0; border-radius: 0; }
.sec-h { display: flex; align-items: baseline; gap: 10px; margin: 0 0 8px; font: 600 11px/1 var(--sk-font-mono); letter-spacing: .1em; text-transform: uppercase; color: var(--sk-ink2); }
.sec-h .n { letter-spacing: .02em; text-transform: none; font-weight: 400; color: var(--sk-ink3); }
</style>
