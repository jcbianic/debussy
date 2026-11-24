<script setup lang="ts">
// A page's rail, drawn by AppPage alone: its head (its button alone: the panel's cross at narrow width, above it the one that
// folds it into a gutter and unfolds it; its label names the aside, and is not drawn), its gutter (an icon per section, with its count when it has one, BaseFold, which declares itself to it: a click unfolds the
// rail, opens the section and puts the focus on it), then its content. Every rail has this grammar with nothing to wire.
defineProps<{ label: string }>();
const aside = useAside();
const sections = provideRailSections();

async function go(section: RailSection) {
  aside.folded.value = false;
  aside.squeezed.value = false;
  section.open.value = true;
  await nextTick();
  section.el.value?.querySelector<HTMLElement>(".fold__head")?.focus();
}
</script>

<template>
  <aside id="page-rail" class="page__rail" :data-drawer="aside.open.value || undefined" :role="aside.narrow.value ? 'dialog' : undefined"
         :aria-modal="aside.narrow.value && aside.open.value ? 'true' : undefined" :aria-label="label" data-test="page-rail">
    <div class="page__rail-head">
      <button v-if="aside.narrow.value" type="button" class="page__close" :aria-label="$t('shell.rail.closePanel')" @click="aside.open.value = false"><UIcon name="i-lucide-x" class="icon-l" /></button>
      <button v-else type="button" class="page__close" :aria-label="asideFolded(aside) ? $t('shell.rail.unfoldPanel') : $t('shell.rail.foldPanel')" aria-controls="page-rail"
              :aria-expanded="!asideFolded(aside)" data-test="aside-fold" @click="asideToggle(aside)">
        <UIcon :name="asideFolded(aside) ? 'i-lucide-panel-right-open' : 'i-lucide-panel-right-close'" class="icon-l" />
      </button>
    </div>
    <nav v-if="!aside.narrow.value" class="page__gutter" :aria-label="$t('shell.rail.sections', { label })" data-test="rail-gutter">
      <button v-for="s in sections" :key="s.title" type="button" class="page__close page__tab" :aria-label="s.count ? `${s.title} (${s.count})` : s.title" @click="go(s)">
        <UIcon :name="s.icon" class="icon-l" /><b v-if="s.count" class="page__count num" data-test="rail-gutter-count">{{ s.count }}</b>
      </button>
    </nav>
    <slot />
  </aside>
</template>
