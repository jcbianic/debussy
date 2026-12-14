<script setup lang="ts">
// A markdown text (what an agent writes), drawn as elements from parseMarkdown's tree, never as HTML text: nothing in it can run. Its
// headings start at h3, under the page's (`under`: how many levels below h1 they start, 2 by default). `outlined` makes it a document of
// sections: its headings carry their id, an internal link (`[voir](#section)`) is a link, and the section the address names (`#md-…`) is
// brought up once the text is there (the router scrolls before it is, and the focus follows the scroll so that Tab goes on from the section).
// An optional slot, `unit`, draws the text unit by unit instead (each block, each list item and sub-item: `markdownUnits`), given the lines
// of the source it takes, `{ from, to }` (from 1), the unit and `under`: a page that comments the text draws its row there, around a
// BaseMarkdownBlock in an element `.md` of its own (the root is then `.md-units`: what the page inserts between the units is not markdown).
// Without it the text is drawn as one document. `page` draws it as a page to read (`md--page`: a serif column, a hierarchy of headings), in both
// modes, unit by unit too: the compact uses (a bubble, a run's result, a question) leave it off and keep their size.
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
  // The page's header shrinks once the page is scrolled, and what is under it moves up: the heading is put back on its line while the page settles.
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
      <template v-for="u in units" :key="u.from"><slot name="unit" :from="u.from" :to="u.to" :unit="u" :under="under" /></template>
    </template>
    <BaseMarkdownBlock v-for="(b, i) in blocks" v-else :key="i" :block="b" :under="under" />
  </div>
</template>
