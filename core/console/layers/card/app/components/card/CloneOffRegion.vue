<script setup lang="ts">
// The region of a clone's off-circuit group (ADR 0104 D3): it reads the clone by the page's own key (useCardClone: one timer), draws the group
// before the tree, arms a card from a branch's pull request and reads again. The page gives it its board, repository and filter, nothing else.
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
