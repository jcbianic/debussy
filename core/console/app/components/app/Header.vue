<script setup lang="ts">
// The header stuck at the top: the drawer's button at narrow width, the breadcrumbs (the crumbs the page declared), the palette's button
// with its shortcut (`paletteKeys`, as the keymap binds it: ADR 0031), the tools on the right (slot `tools`), and at the far right the
// panel's button when the page has a rail folded into a panel (`aside`); `director`, who this browser's badge says is here (their name and
// image, so that none acts under a peer's badge unaware: ADR 0103). Presenter: it knows nothing of the pages or the bricks.
defineProps<{ crumbs: Crumb[]; narrow: boolean; open: boolean; aside: boolean; asideOpen: boolean; paletteKeys?: string[]; director?: Voice | null }>();
defineEmits<{ open: []; aside: []; palette: [] }>();
</script>

<template>
  <header class="topbar">
    <button v-if="narrow" id="nav-menu" type="button" class="topbar__menu" :aria-label="$t('shell.header.openNavigation')" aria-controls="rail" :aria-expanded="open" @click="$emit('open')"><UIcon name="i-lucide-menu" class="icon-xl" /></button>
    <nav :aria-label="$t('shell.header.breadcrumbs')" class="crumbs">
      <template v-for="(c, i) in crumbs" :key="i">
        <UIcon v-if="i" name="i-lucide-chevron-right" class="icon-s crumbs__sep" />
        <NuxtLink v-if="c.home && c.to" :to="c.to" :title="c.label" :aria-label="c.label" class="crumbs__home" data-test="crumb-home"><UIcon name="i-lucide-house" class="icon-m" /></NuxtLink>
        <span v-else-if="i === crumbs.length - 1 || !c.to" :aria-current="i === crumbs.length - 1 ? 'page' : undefined" class="crumbs__cur">{{ c.label }}</span>
        <NuxtLink v-else :to="c.to" :title="c.label">{{ c.label }}</NuxtLink>
      </template>
    </nav>
    <div class="topbar__tools">
      <button type="button" class="topbar__keys" :aria-label="$t('shell.header.commands')" :title="$t('shell.header.commands')" data-test="palette-open" @click="$emit('palette')">
        <UIcon name="i-lucide-command" class="icon-m" /><span v-if="paletteKeys?.length" class="topbar__kbds"><UKbd v-for="(k, i) in paletteKeys" :key="i" :value="k" /></span>
      </button>
      <slot name="tools" />
      <span v-if="director" class="topbar__who" :title="director.name" data-test="director-who">
        <img v-if="director.face" class="topbar__face" :src="director.face" alt="">
        <span v-else class="topbar__face topbar__initial" aria-hidden="true">{{ director.name.charAt(0).toUpperCase() }}</span>
        <span class="topbar__name">{{ director.name }}</span>
      </span>
    </div>
    <button v-if="aside" id="aside-menu" type="button" class="topbar__menu topbar__menu--end" :aria-label="$t('shell.header.openPanel')" aria-controls="page-rail" :aria-expanded="asideOpen" data-test="aside-open" @click="$emit('aside')"><UIcon name="i-lucide-panel-right-open" class="icon-xl" /></button>
  </header>
</template>
