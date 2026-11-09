<script setup lang="ts">
// A link of the sidebar (AppSidebar's navigation, and the instance's at its foot): the icon (or image), the label and its hint, a tag
// (« dev ») and a badge (a count). With the sidebar folded, the icon alone, its label in a tooltip. A presenter: it reads nothing.
defineProps<{ item: NavItem; path: string; collapsed: boolean }>();
const broken = ref(new Set<string>());   // the images that do not load: their icon comes back
</script>

<template>
  <UTooltip :text="item.label" :content="{ side: 'right' }" :disabled="!collapsed">
    <NuxtLink :to="item.to" class="rail__link" :aria-current="isCurrent(item, path) ? 'page' : undefined" :data-test="`nav-${item.id}`">
      <img v-if="item.image && !broken.has(item.image)" :src="item.image" alt="" class="rail__img" @error="broken.add(item.image)">
      <UIcon v-else :name="item.icon" class="icon-l" />
      <span v-if="!collapsed" class="rail__text"><b>{{ item.label }}</b><small v-if="item.hint" :data-test="`nav-${item.id}-hint`">{{ item.hint }}</small></span>
      <span v-if="item.tag" class="rail__chip" :data-test="`nav-${item.id}-tag`">{{ item.tag }}</span>
      <span v-if="item.badge" class="rail__badge"><span aria-hidden="true">{{ item.badge }}</span><span class="sr-only">{{ item.hint ?? item.badge }}</span></span>
    </NuxtLink>
  </UTooltip>
</template>
