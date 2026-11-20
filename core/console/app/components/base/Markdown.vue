<script setup lang="ts">
// A markdown text (what an agent writes), drawn as elements from parseMarkdown's tree, never as HTML text: nothing in it can run. Its
// headings start at h3, under the page's (`under`: how many levels below h1 they start, 2 by default).
const props = withDefaults(defineProps<{ text: string; under?: number }>(), { under: 2 });
const blocks = computed(() => parseMarkdown(props.text));
</script>

<template>
  <div class="md">
    <template v-for="(b, i) in blocks" :key="i">
      <component :is="`h${Math.min(6, b.level + under)}`" v-if="b.kind === 'heading'"><BaseMarkdownInline :nodes="b.inline" /></component>
      <p v-else-if="b.kind === 'paragraph'"><BaseMarkdownInline :nodes="b.inline" /></p>
      <pre v-else-if="b.kind === 'code'" :data-lang="b.lang || undefined"><code>{{ b.text }}</code></pre>
      <blockquote v-else-if="b.kind === 'quote'"><BaseMarkdownInline :nodes="b.inline" /></blockquote>
      <component :is="b.ordered ? 'ol' : 'ul'" v-else-if="b.kind === 'list'" :start="b.start === 1 ? undefined : b.start">
        <li v-for="(item, j) in b.items" :key="j">
          <BaseMarkdownInline :nodes="item.inline" />
          <component :is="item.sub.ordered ? 'ol' : 'ul'" v-if="item.sub" :start="item.sub.start === 1 ? undefined : item.sub.start">
            <li v-for="(sub, k) in item.sub.items" :key="k"><BaseMarkdownInline :nodes="sub.inline" /></li>
          </component>
        </li>
      </component>
      <div v-else-if="b.kind === 'table'" class="md__table">
        <table>
          <thead><tr><th v-for="(c, j) in b.head" :key="j"><BaseMarkdownInline :nodes="c" /></th></tr></thead>
          <tbody><tr v-for="(row, j) in b.rows" :key="j"><td v-for="(c, k) in row" :key="k"><BaseMarkdownInline :nodes="c" /></td></tr></tbody>
        </table>
      </div>
      <hr v-else>
    </template>
  </div>
</template>
