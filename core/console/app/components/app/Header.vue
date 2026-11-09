<script setup lang="ts">
// The header stuck at the top: the drawer's button at narrow width, the breadcrumbs (the crumbs the page declared), the tools on the right
// (slot `tools`), and at the far right the panel's button when the page has a rail folded into a panel (`aside`). Presenter: it knows
// nothing of the pages or the bricks.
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
