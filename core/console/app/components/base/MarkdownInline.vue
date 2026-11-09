<script setup lang="ts">
// The inline marks of BaseMarkdown (text, code, line breaks, strong, emphasis, links), drawn as elements; a link opens apart.
import type { MdInline } from "../../utils/markdown";

defineProps<{ nodes: MdInline[] }>();
</script>

<template>
  <template v-for="(n, i) in nodes" :key="i">
    <template v-if="n.kind === 'text'">{{ n.text }}</template>
    <code v-else-if="n.kind === 'code'">{{ n.text }}</code>
    <br v-else-if="n.kind === 'br'">
    <strong v-else-if="n.kind === 'strong'"><BaseMarkdownInline :nodes="n.children" /></strong>
    <em v-else-if="n.kind === 'em'"><BaseMarkdownInline :nodes="n.children" /></em>
    <a v-else :href="n.href" target="_blank" rel="noopener noreferrer"><BaseMarkdownInline :nodes="n.children" /></a>
  </template>
</template>
