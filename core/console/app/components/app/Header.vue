<script setup lang="ts">
// `crumbs`, a getter: the server sets the header up before the page, whose crumbs it then waits for (`useCrumbsDrawn`).
const props = defineProps<{ crumbs: () => Crumb[]; narrow: boolean; open: boolean; aside: boolean; asideOpen: boolean; paletteKeys?: string[]; director?: Voice | null }>();
defineEmits<{ open: []; aside: []; palette: [] }>();
// On a phone the pills of the machine, the instance and the versions stand behind one button (topbar.css); going elsewhere closes them.
const status = ref(false);
useCrumbsDrawn();
const shown = computed(() => props.crumbs());
watch(shown, () => { status.value = false; });
</script>

<template>
  <header class="topbar">
    <button v-if="narrow" id="nav-menu" type="button" class="topbar__menu" :aria-label="$t('shell.header.openNavigation')" aria-controls="rail" :aria-expanded="open" @click="$emit('open')"><UIcon name="i-lucide-menu" class="icon-xl" /></button>
    <nav :aria-label="$t('shell.header.breadcrumbs')" class="crumbs">
      <template v-for="(c, i) in shown" :key="i">
        <UIcon v-if="i" name="i-lucide-chevron-right" class="icon-s crumbs__sep" />
        <NuxtLink v-if="c.home && c.to" :to="c.to" :title="c.label" :aria-label="c.label" class="crumbs__home" data-test="crumb-home"><UIcon name="i-lucide-house" class="icon-m" /></NuxtLink>
        <span v-else-if="i === shown.length - 1 || !c.to" :aria-current="i === shown.length - 1 ? 'page' : undefined" class="crumbs__cur">{{ c.label }}</span>
        <NuxtLink v-else :to="c.to" :title="c.label">{{ c.label }}</NuxtLink>
      </template>
    </nav>
    <div class="topbar__tools">
      <button type="button" class="topbar__keys" :aria-label="$t('shell.header.commands')" :title="$t('shell.header.commands')" data-test="palette-open" @click="$emit('palette')">
        <UIcon name="i-lucide-command" class="icon-m" /><span v-if="paletteKeys?.length" class="topbar__kbds"><UKbd v-for="(k, i) in paletteKeys" :key="i" :value="k" /></span>
      </button>
      <button type="button" class="topbar__status" :aria-expanded="status" aria-controls="topbar-status" data-test="status-open" @click="status = !status"><span class="topbar__status-dot" aria-hidden="true" />{{ $t('shell.header.status') }}</button>
      <div id="topbar-status" class="topbar__more" :data-open="status || undefined"><slot name="tools" /></div>
      <span v-if="director" class="topbar__who" :title="director.name" data-test="director-who">
        <BasePersonaFace :voice="director" class="topbar__face" size="s" />
        <span class="topbar__name">{{ director.name }}</span>
      </span>
    </div>
    <button v-if="aside" id="aside-menu" type="button" class="topbar__menu topbar__menu--end" :aria-label="$t('shell.header.openPanel')" aria-controls="page-rail" :aria-expanded="asideOpen" data-test="aside-open" @click="$emit('aside')"><UIcon name="i-lucide-panel-right-open" class="icon-xl" /></button>
  </header>
</template>
