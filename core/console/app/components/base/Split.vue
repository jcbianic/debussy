<script setup lang="ts">
// Une page et son rail : le contenu (slot `main`) et, à droite, un rail qui part tout en haut de la page (slot `rail`) ; sous 1100 px
// le rail passe sous le contenu. `label` nomme le rail pour les lecteurs d'écran.
defineProps<{ label: string }>();
</script>

<template>
  <div class="split">
    <div class="split__main"><slot name="main" /></div>
    <aside class="split__rail" :aria-label="label"><slot name="rail" /></aside>
  </div>
</template>
