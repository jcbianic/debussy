<script setup lang="ts">
import type { ScrollEdges } from "../../utils/scroll";
import type { TabCount } from "../../composables/useObservabilityCounts";

const props = defineProps<{ tabs: readonly { to: string; label: string; apart?: boolean }[]; label: string; counts?: Readonly<Record<string, TabCount>> }>();

/** What a tab's badge draws: its number (« – » before it is read, nothing under a mark alone), what it counts, its mark. */
function badge(label: string): { said: string; title?: string; mark?: string } {
  const n = props.counts?.[label];
  if (typeof n !== "object" || n === null) return { said: String(n ?? "–") };
  return { said: n.count === undefined ? "" : String(n.count), title: n.count === undefined ? undefined : [n.title, n.mark].filter(Boolean).join(", ") || undefined, mark: n.mark };
}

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
    <NuxtLink v-for="t in tabs" :key="t.to.split('?')[0]" :to="t.to" aria-current-value="page" class="tabs__tab" :data-apart="t.apart || undefined" :data-test="`tab-${t.label}`">{{ t.label }}<span v-if="counts?.[t.label] !== undefined" class="tabs__count" :title="badge(t.label).title" :role="badge(t.label).title ? 'img' : undefined" :aria-label="badge(t.label).title" :data-test="`tab-count-${t.label}`">{{ badge(t.label).said }}<UIcon v-if="badge(t.label).mark" name="i-lucide-pause" class="tabs__mark icon-s" :aria-label="badge(t.label).mark" :title="badge(t.label).mark" :data-test="`tab-mark-${t.label}`" /></span></NuxtLink>
  </nav>
</template>
