<script setup lang="ts">
const props = withDefaults(defineProps<{ text: string; under?: number; outlined?: boolean; page?: boolean }>(), { under: 2, outlined: false, page: false });
const route = useRoute();
const root = useTemplateRef<HTMLElement>("root");
const slots = useSlots();
const blocks = computed(() => parseMarkdown(props.text));
const units = computed(() => (slots.unit ? markdownUnits(blocks.value) : []));
provide("mdOutlined", toRef(props, "outlined"));
let settling: ResizeObserver | undefined;
function reach() {
  settling?.disconnect();
  if (!props.outlined) return;
  const id = route.hash.slice(1);
  if (!id || !blocks.value.some((b) => b.kind === "heading" && b.id === id)) return;
  const heading = document.getElementById(id);
  heading?.scrollIntoView({ block: "start" });
  heading?.focus({ preventScroll: true });
  if (!heading || typeof ResizeObserver === "undefined") return;
  settling = new ResizeObserver(() => heading.scrollIntoView({ block: "start", behavior: "instant" }));
  settling.observe(document.documentElement);
  if (root.value) settling.observe(root.value);   // a page whose text scrolls inside it (the document never does) moves the heading with no change of the document's size
  setTimeout(() => settling?.disconnect(), 500);
}
onBeforeUnmount(() => settling?.disconnect());
onMounted(reach);
watch([() => route.hash, blocks], reach, { flush: "post" });
</script>

<template>
  <div ref="root" :class="[slots.unit ? 'md-units' : 'md', { 'md--page': page }]">
    <template v-if="slots.unit">
      <template v-for="(u, i) in units" :key="u.from"><slot name="unit" :from="u.from" :to="u.to" :unit="u" :under="under" :first="!i" :last="i === units.length - 1" /></template>
    </template>
    <BaseMarkdownBlock v-for="(b, i) in blocks" v-else :key="i" :block="b" :under="under" />
  </div>
</template>
