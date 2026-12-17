<script setup lang="ts">
// The region of a clone's spent group (ADR 0104 D3): it reads the clone by the page's own key (useCardClone: one timer) and draws the worktrees of
// finished cards before the tree. The page gives it its board, repository and filter, nothing else.
const props = defineProps<{ board: string; repository: string; query: string }>();
const { spent, shown } = useCardCloneSpent(toRef(props, "board"), toRef(props, "repository"), toRef(props, "query"));
</script>

<template>
  <CardCloneSpent v-if="spent.length" :branches="shown" :all="spent" :total="spent.length" />
</template>
