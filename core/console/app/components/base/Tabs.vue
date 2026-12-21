<script setup lang="ts">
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
