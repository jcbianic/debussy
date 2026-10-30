<script setup lang="ts">
import type { Diff } from "~/utils/releases";
defineProps<{ lines: Diff[] }>();
</script>
<template><pre class="r-diff" tabindex="0"><span v-for="(l, i) in lines" :key="i" :data-k="l.kind">{{ l.text }}</span></pre></template>
