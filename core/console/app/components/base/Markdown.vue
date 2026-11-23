<script setup lang="ts">
// A markdown text (what an agent writes), drawn as elements from parseMarkdown's tree, never as HTML text: nothing in it can run. Its
// headings start at h3, under the page's (`under`: how many levels below h1 they start, 2 by default). `outlined` makes it a document of
// sections: its headings carry their id, an internal link (`[voir](#section)`) is a link, and the section the address names (`#md-…`) is
// brought up once the text is there (the router scrolls before it is, and the focus follows the scroll so that Tab goes on from the section).
// Two optional slots, `gutter` (inside each block and each list item, before its text) and `after` (after each block, and after each item's
// text), receive the lines of the source the block or item takes, `{ from, to }` (from 1): a page that comments the text draws its margin
// and its notes there. Without them nothing is added.
const props = withDefaults(defineProps<{ text: string; under?: number; outlined?: boolean }>(), { under: 2, outlined: false });
const route = useRoute();
const slots = useSlots();
/** Where a block or an item sits in the source, said on its element only when the page draws a margin (`data-from`, `data-to`: what a drag over the text reads). */
const at = (x: { from: number; to: number }) => (slots.gutter ? { "data-from": x.from, "data-to": x.to } : {});
const blocks = computed(() => parseMarkdown(props.text));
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
  setTimeout(() => settling?.disconnect(), 500);
}
onBeforeUnmount(() => settling?.disconnect());
onMounted(reach);
watch([() => route.hash, blocks], reach, { flush: "post" });
</script>

<template>
  <div class="md">
    <template v-for="(b, i) in blocks" :key="i">
      <component :is="`h${Math.min(6, b.level + under)}`" v-if="b.kind === 'heading'" v-bind="at(b)" :id="outlined ? b.id : undefined" :tabindex="outlined ? -1 : undefined"><slot name="gutter" :from="b.from" :to="b.to" /><BaseMarkdownInline :nodes="b.inline" /></component>
      <p v-else-if="b.kind === 'paragraph'" v-bind="at(b)"><slot name="gutter" :from="b.from" :to="b.to" /><BaseMarkdownInline :nodes="b.inline" /></p>
      <pre v-else-if="b.kind === 'code'" v-bind="at(b)" :data-lang="b.lang || undefined"><slot name="gutter" :from="b.from" :to="b.to" /><code>{{ b.text }}</code></pre>
      <blockquote v-else-if="b.kind === 'quote'" v-bind="at(b)"><slot name="gutter" :from="b.from" :to="b.to" /><BaseMarkdownInline :nodes="b.inline" /></blockquote>
      <component :is="b.ordered ? 'ol' : 'ul'" v-else-if="b.kind === 'list'" :start="b.start === 1 ? undefined : b.start">
        <li v-for="(item, j) in b.items" :key="j" v-bind="at(item)">
          <slot name="gutter" :from="item.from" :to="item.to" />
          <BaseMarkdownInline :nodes="item.inline" />
          <slot name="after" :from="item.from" :to="item.to" />
          <component :is="item.sub.ordered ? 'ol' : 'ul'" v-if="item.sub" :start="item.sub.start === 1 ? undefined : item.sub.start">
            <li v-for="(sub, k) in item.sub.items" :key="k" v-bind="at(sub)">
              <slot name="gutter" :from="sub.from" :to="sub.to" />
              <BaseMarkdownInline :nodes="sub.inline" />
              <slot name="after" :from="sub.from" :to="sub.to" />
            </li>
          </component>
        </li>
      </component>
      <div v-else-if="b.kind === 'table'" class="md__table" v-bind="at(b)">
        <slot name="gutter" :from="b.from" :to="b.to" />
        <table>
          <thead><tr><th v-for="(c, j) in b.head" :key="j"><BaseMarkdownInline :nodes="c" /></th></tr></thead>
          <tbody><tr v-for="(row, j) in b.rows" :key="j"><td v-for="(c, k) in row" :key="k"><BaseMarkdownInline :nodes="c" /></td></tr></tbody>
        </table>
      </div>
      <hr v-else>
      <slot v-if="b.kind !== 'list'" name="after" :from="b.from" :to="b.to" />
    </template>
  </div>
</template>
