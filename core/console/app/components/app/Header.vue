<script setup lang="ts">
// L'en-tête collé en haut : le bouton du tiroir en largeur étroite, le fil d'Ariane (les miettes que la page a déclarées), les outils
// à droite (slot `tools`), et tout à droite le bouton du panneau quand la page a un rail replié en panneau (`aside`). Présentateur : il ne
// sait rien des pages ni des briques.
defineProps<{ crumbs: Crumb[]; narrow: boolean; open: boolean; aside: boolean; asideOpen: boolean }>();
defineEmits<{ open: []; aside: [] }>();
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
    <button v-if="aside" id="aside-menu" type="button" class="topbar__menu topbar__menu--end" aria-label="Ouvrir le panneau" aria-controls="page-rail" :aria-expanded="asideOpen" data-test="aside-open" @click="$emit('aside')"><UIcon name="i-lucide-panel-right-open" class="icon-xl" /></button>
  </header>
</template>
