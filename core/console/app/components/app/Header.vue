<script setup lang="ts">
// L'en-tête collé en haut : le bouton du tiroir en largeur étroite, le fil d'Ariane (les miettes que la page a déclarées), les outils
// à droite (slot `tools`). Présentateur : il ne sait rien des pages ni des briques.
defineProps<{ crumbs: Crumb[]; narrow: boolean; open: boolean }>();
defineEmits<{ open: [] }>();
</script>

<template>
  <header class="topbar">
    <button v-if="narrow" id="nav-menu" type="button" class="topbar__menu" aria-label="Ouvrir la navigation" aria-controls="rail" :aria-expanded="open" @click="$emit('open')"><UIcon name="i-lucide-menu" class="icon-xl" /></button>
    <nav aria-label="Fil d'Ariane" class="crumbs">
      <template v-for="(c, i) in crumbs" :key="i">
        <UIcon v-if="i" name="i-lucide-chevron-right" class="icon-s crumbs__sep" />
        <span v-if="i === crumbs.length - 1 || !c.to" :aria-current="i === crumbs.length - 1 ? 'page' : undefined" class="crumbs__cur">{{ c.label }}</span>
        <NuxtLink v-else :to="c.to">{{ c.label }}</NuxtLink>
      </template>
    </nav>
    <div class="topbar__tools"><slot name="tools" /></div>
  </header>
</template>
