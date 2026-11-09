<script setup lang="ts">
// The frame of every page, the grammar the bricks share: the page fills slots, the shell does the rest. `title`, `meta` and `actions` make
// the header; the default slot, the content, across the column's whole width. `rail`, when given: a rail on the right that starts at the
// very top, and under 1100 px a panel that slides in from the right, opened by the header's button and closed by its cross, the scrim,
// Escape or a navigation. `railLabel` names the rail and titles the panel. The page has nothing to wire: the frame declares its rail to
// the shell (useAsideClaim), the layout holds its behaviour (useAsideDrawer). The rail is there or not from the frame's creation.
withDefaults(defineProps<{ railLabel?: string }>(), { railLabel: "Détails" });
const aside = useSlots().rail ? useAsideClaim() : null;
</script>

<template>
  <div class="page" :data-rail="aside ? '' : undefined">
    <div class="page__main" :inert="aside?.open.value || undefined">
      <BasePageHeader v-if="$slots.title">
        <template #title><slot name="title" /></template>
        <template #meta><slot name="meta" /></template>
        <template #actions><slot name="actions" /></template>
      </BasePageHeader>
      <slot />
    </div>
    <template v-if="aside">
      <div v-if="aside.open.value" class="page__scrim" aria-hidden="true" @click="aside.open.value = false" />
      <aside id="page-rail" class="page__rail" :data-drawer="aside.open.value || undefined" :role="aside.narrow.value ? 'dialog' : undefined"
             :aria-modal="aside.narrow.value && aside.open.value ? 'true' : undefined" :aria-label="railLabel" data-test="page-rail">
        <div v-if="aside.narrow.value" class="page__rail-head">
          <b>{{ railLabel }}</b>
          <button type="button" class="page__close" aria-label="Fermer le panneau" @click="aside.open.value = false"><UIcon name="i-lucide-x" class="icon-l" /></button>
        </div>
        <slot name="rail" />
      </aside>
    </template>
  </div>
</template>
