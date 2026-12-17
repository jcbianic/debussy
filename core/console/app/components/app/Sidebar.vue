<script setup lang="ts">
// The V2 sidebar (brand, fold, navigation in sections, each under its header when it has one, and at its foot the `foot` slot: the instance, the account, the appearance). Presenter: the sections come from the bricks
// through the layout, the fold and drawer state too, the brand (whom the console runs for: its name, its logo, Debussy's when it has none
// or it does not load) and `tag`, a word set on the brand (a dev instance: « dev »); it only emits `toggle` (fold, unfold) and `close`
// (close the drawer: the fold button, and any link chosen while it is open, the current page's too, which no route change would close). `foldKeys`: the shortcut that folds it, as the keymap binds it (app/utils/keys.ts).
const props = defineProps<{ sections: NavSection[]; brand: Brand; path: string; collapsed: boolean; narrow: boolean; open: boolean; tag?: string; foldKeys?: string[] }>();
const { t } = useI18n();
const folded = computed(() => props.collapsed && !props.narrow);   // the drawer (narrow) is never drawn in icons: it has no fold button, only its cross
const broken = ref(false);
watch(() => props.brand.logo, () => { broken.value = false; });
const emit = defineEmits<{ toggle: []; close: []; resume: [id: string] }>();
const choose = (e: MouseEvent) => {   // a plain click on a link, in the drawer: it closes (a button, a modified click or another button keeps it open)
  if (props.narrow && props.open && e.button === 0 && !(e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) && (e.target as Element).closest("a[href]")) emit("close");
};
</script>

<template>
  <aside id="rail" class="rail" :data-collapsed="folded || undefined" :data-drawer="open || undefined" :role="narrow ? 'dialog' : undefined" :aria-modal="narrow && open ? 'true' : undefined" :aria-label="t('shell.sidebar.navigation')" @click="choose">
    <div class="rail__brand">
      <NuxtLink to="/" class="rail__id" :aria-label="t('shell.sidebar.home', { name: brand.name })" data-test="brand">
        <span class="rail__logo">
          <img :src="brand.logo && !broken ? brand.logo : '/debussy-mark.svg'" alt="" width="42" height="42" data-test="brand-logo" @error="broken = true">
          <span v-if="tag" class="rail__tag" data-test="brand-tag">{{ tag }}</span>
        </span>
        <span v-if="!folded" class="rail__who"><b data-test="brand-name">{{ brand.name }}</b><small>{{ brand.by }}</small></span>
      </NuxtLink>
      <button v-if="narrow" type="button" class="rail__fold" :aria-label="t('shell.sidebar.closeNavigation')" @click="$emit('close')"><UIcon name="i-lucide-x" class="icon-l" /></button>
      <UTooltip v-else :text="folded ? t('shell.sidebar.unfold') : t('shell.sidebar.fold')" :content="{ side: 'right' }" :kbds="foldKeys">
        <button type="button" class="rail__fold" :aria-label="folded ? t('shell.sidebar.unfold') : t('shell.sidebar.fold')" :aria-expanded="!folded" @click="$emit('toggle')">
          <UIcon :name="folded ? 'i-lucide-panel-left-open' : 'i-lucide-panel-left-close'" class="icon-l" />
        </button>
      </UTooltip>
    </div>

    <nav class="rail__nav" :aria-label="t('shell.sidebar.navigation')">
      <section v-for="section in sections" :key="section.id" class="rail__group">
        <h2 v-if="section.label" class="rail__section" :data-test="`nav-section-${section.id}`">{{ section.label }}</h2>
        <template v-for="item in section.items" :key="item.id">
          <p v-if="item.heading && !folded" class="rail__heading" :data-test="`nav-${item.id}-heading`">{{ item.heading }}</p>
          <hr v-else-if="item.heading || item.divider" class="rail__divider" :data-test="`nav-${item.id}-divider`">
          <AppRailLink :item="item" :path="path" :collapsed="folded" @resume="$emit('resume', $event)" />
        </template>
      </section>
    </nav>

    <div v-if="$slots.foot" class="rail__foot"><slot name="foot" /></div>
  </aside>
</template>
