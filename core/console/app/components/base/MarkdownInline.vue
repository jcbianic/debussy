<script setup lang="ts">
import type { MdInline } from "../../utils/markdown";

defineProps<{ nodes: MdInline[] }>();
const route = useRoute();
const outlined = inject<Ref<boolean | undefined>>("mdOutlined", ref(false));
</script>

<template>
  <template v-for="(n, i) in nodes" :key="i">
    <template v-if="n.kind === 'text'">{{ n.text }}</template>
    <code v-else-if="n.kind === 'code'">{{ n.text }}</code>
    <br v-else-if="n.kind === 'br'">
    <strong v-else-if="n.kind === 'strong'"><BaseMarkdownInline :nodes="n.children" /></strong>
    <em v-else-if="n.kind === 'em'"><BaseMarkdownInline :nodes="n.children" /></em>
    <template v-else-if="n.href.startsWith('#')">
      <NuxtLink v-if="outlined" :to="{ query: route.query, hash: n.href }" replace><BaseMarkdownInline :nodes="n.children" /></NuxtLink>
      <BaseMarkdownInline v-else :nodes="n.children" />
    </template>
    <a v-else :href="n.href" target="_blank" rel="noopener noreferrer"><BaseMarkdownInline :nodes="n.children" /></a>
  </template>
</template>
