<script setup lang="ts">
// A link of the sidebar (AppSidebar's navigation, and the instance's at its foot): the icon (or an image, or the icon on a tile of its
// tint: a board's look), the label and its hint, a tag (« dev »), a badge (a count) and a pipeline (its cards by state, a bar). With the
// sidebar folded, the icon alone, its label and its shortcut in a tooltip; unfolded, the tooltip says its shortcut when it has one. A
// presenter: it reads nothing.
defineProps<{ item: NavItem; path: string; collapsed: boolean }>();
const broken = ref(new Set<string>());   // the images that do not load: their icon comes back
</script>

<template>
  <UTooltip :text="item.label" :kbds="kbds(item.keys?.[0])" :content="{ side: 'right' }" :disabled="!collapsed && !item.keys?.length">
    <NuxtLink :to="item.to" class="rail__link" :aria-current="isCurrent(item, path) ? 'page' : undefined" :data-test="`nav-${item.id}`">
      <img v-if="item.image && !broken.has(item.image)" :src="item.image" alt="" class="rail__img" @error="broken.add(item.image)">
      <BaseMark v-else-if="item.tint" :icon="item.icon" :tint="item.tint" :data-test="`nav-${item.id}-mark`" />
      <UIcon v-else :name="item.icon" class="icon-l" />
      <span v-if="!collapsed" class="rail__text"><b>{{ item.label }}</b><small v-if="item.hint" :data-test="`nav-${item.id}-hint`">{{ item.hint }}</small>
        <span v-if="item.pipeline?.length" class="rail__pipe" role="img" :data-test="`nav-${item.id}-pipeline`"
              :aria-label="`Cartes par état : ${item.pipeline.map((s) => `${s.label} ${s.n}`).join(', ')}`">
          <i v-for="s in item.pipeline" :key="s.id" :data-empty="s.n ? undefined : ''" :style="{ flex: s.n, background: `color-mix(in oklab, var(--sk-rail-ok) ${s.progress}%, var(--sk-rail-ink2))` }" :title="`${s.label} : ${s.n}`" />
        </span></span>
      <span v-if="item.tag" class="rail__chip" :data-test="`nav-${item.id}-tag`">{{ item.tag }}</span>
      <span v-if="item.badge" class="rail__badge"><span aria-hidden="true">{{ item.badge }}</span><span class="sr-only">{{ item.hint ?? item.badge }}</span></span>
    </NuxtLink>
  </UTooltip>
</template>
