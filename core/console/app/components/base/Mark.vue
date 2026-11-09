<script setup lang="ts">
// A mark: an icon on a tile of a tint, a colour of the skin's palette that a thing takes to be told apart at a glance (a board's look);
// without a tint, the skin's neutral tile. `size`: s in a line (the sidebar, a table), l beside a page's title. Decorative: what it marks
// is named beside it. A presenter.
withDefaults(defineProps<{ icon: string; tint?: string; size?: "s" | "l" }>(), { tint: "", size: "s" });
</script>

<template>
  <span class="mark" :data-tint="tint || undefined" :data-size="size" aria-hidden="true"><UIcon :name="icon" class="mark__icon" /></span>
</template>
