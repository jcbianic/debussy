<script setup lang="ts">
// Tabs that are pages: a link each, the current one marked by the router (`aria-current`). `label` names them for screen readers;
// `counts`, by tab label, a badge on the tab of what it holds; `null` is a count not read yet: the badge says "–", so the tabs do not jump; `undefined`, no badge.
defineProps<{ tabs: readonly { to: string; label: string }[]; label: string; counts?: Readonly<Record<string, number | null | undefined>> }>();
</script>

<template>
  <nav class="tabs" :aria-label="label">
    <NuxtLink v-for="t in tabs" :key="t.to" :to="t.to" class="tabs__tab" :data-test="`tab-${t.label}`">{{ t.label }}<span v-if="counts?.[t.label] !== undefined" class="tabs__count" :data-test="`tab-count-${t.label}`">{{ counts[t.label] ?? "–" }}</span></NuxtLink>
  </nav>
</template>
