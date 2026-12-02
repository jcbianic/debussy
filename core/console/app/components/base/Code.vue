<script setup lang="ts">
// A block of code in colour: `of` is a fence's language or a file's path (`highlight`). What falls through (data-lang, class) lands on the <pre>.
const props = defineProps<{ text: string; of: string }>();
const lines = computed(() => highlight(props.text.split("\n"), props.of));
</script>

<template><pre><code><template v-for="(line, i) in lines" :key="i"><BaseTokens :tokens="line" /><template v-if="i < lines.length - 1">{{ "\n" }}</template></template></code></pre></template>
