<script setup lang="ts">
// Une page et son rail : le contenu (slot `main`) et, à droite, un rail qui part tout en haut de la page (slot `rail`). Sous 1100 px
// (`narrow`) le rail est un panneau qui glisse depuis la droite par-dessus la page : `open` l'ouvre, il émet `close` (sa croix, le voile).
// `label` nomme le rail pour les lecteurs d'écran et titre le panneau.
defineProps<{ label: string; narrow: boolean; open: boolean }>();
defineEmits<{ close: [] }>();
</script>

<template>
  <div class="split">
    <div class="split__main" :inert="open || undefined"><slot name="main" /></div>
    <div v-if="open" class="split__scrim" aria-hidden="true" @click="$emit('close')" />
    <aside id="page-rail" class="split__rail" :data-drawer="open || undefined" :role="narrow ? 'dialog' : undefined" :aria-modal="narrow && open ? 'true' : undefined" :aria-label="label" data-test="page-rail">
      <div v-if="narrow" class="split__head">
        <b>{{ label }}</b>
        <button type="button" class="split__close" aria-label="Fermer le panneau" @click="$emit('close')"><UIcon name="i-lucide-x" class="icon-l" /></button>
      </div>
      <slot name="rail" />
    </aside>
  </div>
</template>
