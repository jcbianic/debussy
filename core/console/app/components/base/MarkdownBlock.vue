<script setup lang="ts">
// One block of BaseMarkdown, drawn as elements (a heading under the page's by `under`, its id in a document of sections). A page that draws a
// text unit by unit (BaseMarkdown's `unit` slot) draws each one with it and gives it `unit`: a list item comes as a list of that item alone,
// one level in for a sub-item (`depth`), the list's space after it only when it closes the list (`end`).
import type { MdBlock, MdUnit } from "../../utils/markdown";

withDefaults(defineProps<{ block: MdBlock; under?: number; unit?: Pick<MdUnit, "depth" | "end"> }>(), { under: 2, unit: undefined });
const outlined = inject<Ref<boolean | undefined>>("mdOutlined", ref(false));
</script>

<template>
  <component :is="`h${Math.min(6, block.level + under)}`" v-if="block.kind === 'heading'" :id="outlined ? block.id : undefined" :tabindex="outlined ? -1 : undefined"><BaseMarkdownInline :nodes="block.inline" /></component>
  <p v-else-if="block.kind === 'paragraph'"><BaseMarkdownInline :nodes="block.inline" /></p>
  <BaseCode v-else-if="block.kind === 'code'" :text="block.text" :of="block.lang" :data-lang="block.lang || undefined" />
  <blockquote v-else-if="block.kind === 'quote'"><BaseMarkdownInline :nodes="block.inline" /></blockquote>
  <component :is="block.ordered ? 'ol' : 'ul'" v-else-if="block.kind === 'list'" :start="block.start === 1 ? undefined : block.start" :class="{ md__alone: unit }" :data-depth="unit?.depth || undefined" :data-end="unit?.end || undefined">
    <li v-for="(item, j) in block.items" :key="j">
      <BaseMarkdownInline :nodes="item.inline" />
      <BaseCode v-for="(c, k) in item.code" :key="k" :text="c.text" :of="c.lang" :data-lang="c.lang || undefined" />
      <BaseMarkdownBlock v-if="item.sub" :block="item.sub" :under="under" />
    </li>
  </component>
  <div v-else-if="block.kind === 'table'" class="md__table">
    <table>
      <thead><tr><th v-for="(c, j) in block.head" :key="j"><BaseMarkdownInline :nodes="c" /></th></tr></thead>
      <tbody><tr v-for="(row, j) in block.rows" :key="j"><td v-for="(c, k) in row" :key="k"><BaseMarkdownInline :nodes="c" /></td></tr></tbody>
    </table>
  </div>
  <hr v-else>
</template>
