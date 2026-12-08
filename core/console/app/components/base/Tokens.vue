<script setup lang="ts">
// One line of code, as `highlight` cut it: a span with its kind (`data-tok`) for each token that has one, the others as bare text. The
// template stays on one line: a break or an indent between tags would be white space the compiler condenses, and the line would not be its text.
defineProps<{ tokens: readonly { text: string; kind?: string; changed?: boolean }[] }>();
</script>

<template><template v-for="(t, i) in tokens" :key="i"><span v-if="t.kind || t.changed" :data-tok="t.kind" :data-changed="t.changed || undefined">{{ t.text }}</span><template v-else>{{ t.text }}</template></template></template>
