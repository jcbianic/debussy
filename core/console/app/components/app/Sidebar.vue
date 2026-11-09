<script setup lang="ts">
// The V2 sidebar (brand, fold, navigation, and at its foot the `foot` slot: the account, the appearance). Presenter: the entries come from the bricks
// through the layout, the fold and drawer state too, and `tag`, a word set on the brand (a dev instance: « dev »); it only emits `toggle`
// (fold, unfold) and `close` (close the drawer).
defineProps<{ items: NavItem[]; path: string; collapsed: boolean; narrow: boolean; open: boolean; tag?: string }>();
defineEmits<{ toggle: []; close: [] }>();
const broken = ref(new Set<string>());   // the images that do not load: their icon comes back
</script>

<template>
  <aside id="rail" class="rail" :data-collapsed="collapsed || undefined" :data-drawer="open || undefined" :role="narrow ? 'dialog' : undefined" :aria-modal="narrow && open ? 'true' : undefined" aria-label="Navigation">
    <div class="rail__brand">
      <NuxtLink to="/" class="rail__id" aria-label="Debussy, accueil">
        <span class="rail__logo"><img src="/debussy.svg" alt="" width="40" height="40"><span v-if="tag" class="rail__tag" data-test="brand-tag">{{ tag }}</span></span>
        <span v-if="!collapsed" class="rail__who"><b>Debussy</b><small>console</small></span>
      </NuxtLink>
      <button v-if="narrow" type="button" class="rail__fold" aria-label="Fermer la navigation" @click="$emit('close')"><UIcon name="i-lucide-x" class="icon-l" /></button>
      <UTooltip v-else :text="collapsed ? 'Déplier la barre' : 'Replier la barre'" :content="{ side: 'right' }" :kbds="['meta', 'B']">
        <button type="button" class="rail__fold" :aria-label="collapsed ? 'Déplier la barre' : 'Replier la barre'" :aria-expanded="!collapsed" @click="$emit('toggle')">
          <UIcon :name="collapsed ? 'i-lucide-panel-left-open' : 'i-lucide-panel-left-close'" class="icon-l" />
        </button>
      </UTooltip>
    </div>

    <nav class="rail__nav" aria-label="Navigation">
      <UTooltip v-for="item in items" :key="item.id" :text="item.label" :content="{ side: 'right' }" :disabled="!collapsed">
        <NuxtLink :to="item.to" class="rail__link" :aria-current="isCurrent(item, path) ? 'page' : undefined" :data-test="`nav-${item.id}`">
          <img v-if="item.image && !broken.has(item.image)" :src="item.image" alt="" class="rail__img" @error="broken.add(item.image)">
          <UIcon v-else :name="item.icon" class="icon-l" />
          <span v-if="!collapsed" class="rail__text"><b>{{ item.label }}</b><small v-if="item.hint">{{ item.hint }}</small></span>
          <span v-if="item.badge" class="rail__badge"><span aria-hidden="true">{{ item.badge }}</span><span class="sr-only">{{ item.hint ?? item.badge }}</span></span>
        </NuxtLink>
      </UTooltip>
    </nav>

    <div v-if="$slots.foot" class="rail__foot"><slot name="foot" /></div>
  </aside>
</template>
