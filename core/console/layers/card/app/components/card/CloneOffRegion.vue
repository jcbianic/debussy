<script setup lang="ts">
// Region (ADR 0104 D3): reads the clone by the page's own key (useCardClone: one timer).
const props = defineProps<{ board: string; repository: string; query: string }>();
const el = ref<HTMLElement>();
const now = useNow();
const { tree, stale, off, shown, rows, live, arm, copy } = useCardCloneOff(toRef(props, "board"), toRef(props, "repository"), toRef(props, "query"), () => el.value);
</script>

<template>
  <div v-if="tree" ref="el">
    <CardCloneOff :branches="shown" :total="off.length" :pulls-why="tree.pulls_why" :stale="stale" :now="now" :rows="rows" @arm="arm" @copy="copy" />
    <p class="sr-only" role="status" aria-live="polite" data-test="clone-off-live">{{ live }}</p>
  </div>
</template>
