<script setup lang="ts">
// Tabs that are pages: a link each, the current one marked by the router (`aria-current`). `label` names them for screen readers;
// `counts`, by tab label, a badge on the tab of what it holds (a number, or `{ count?, mark }`: a mark, an icon named by `mark`, shown even with no count); `null` is a count not read yet: the badge says "–", so the tabs do not jump; `undefined`, no badge.
// `apart` on a tab (Sources, Updates in the Library): a rule before it (`data-apart`), for a view that is no shelf of the others.
// The row scrolls when its tabs do not all fit, and fades at the edge where tabs are left to see (`data-fade`: start, end or both; none when
// they all fit): measured as it scrolls, as it is resized and as its tabs change.
import type { ScrollEdges } from "../../utils/scroll";
import type { TabCount, TabMark } from "../../composables/useObservabilityCounts";

const props = defineProps<{ tabs: readonly { to: string; label: string; apart?: boolean }[]; label: string; counts?: Readonly<Record<string, TabCount>> }>();

const row = ref<HTMLElement | null>(null);
const fade = ref<ScrollEdges>();
function measure() {
  if (row.value) fade.value = scrollEdges(row.value);
}
watch(() => [props.tabs, props.counts], () => nextTick(measure));
onMounted(() => {
  measure();
  if (typeof ResizeObserver === "undefined" || !row.value) return;
  const watching = new ResizeObserver(measure);
  watching.observe(row.value);
  onBeforeUnmount(() => watching.disconnect());
});
</script>

<template>
  <nav ref="row" class="tabs" :aria-label="label" :data-fade="fade" @scroll.passive="measure">
    <NuxtLink v-for="t in tabs" :key="t.to.split('?')[0]" :to="t.to" class="tabs__tab" :data-apart="t.apart || undefined" :data-test="`tab-${t.label}`">{{ t.label }}<span v-if="counts?.[t.label] !== undefined" class="tabs__count" :data-test="`tab-count-${t.label}`"><template v-if="typeof counts[t.label] === 'object' && counts[t.label] !== null"><template v-if="(counts[t.label] as TabMark).count !== undefined">{{ (counts[t.label] as TabMark).count }}</template><UIcon name="i-lucide-pause" class="tabs__mark icon-s" :aria-label="(counts[t.label] as TabMark).mark" :title="(counts[t.label] as TabMark).mark" :data-test="`tab-mark-${t.label}`" /></template><template v-else>{{ counts[t.label] ?? "–" }}</template></span></NuxtLink>
  </nav>
</template>
