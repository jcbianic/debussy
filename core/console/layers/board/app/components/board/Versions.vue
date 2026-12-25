<script setup lang="ts">
import type { BoardVersionView } from "../../utils/boardVersions";

defineProps<{ versions: readonly BoardVersionView[] }>();
</script>

<template>
  <ul class="table-wrap board-versions" role="list" :aria-label="$t('board.versions.list')" data-test="board-versions">
    <BoardVersion v-for="v in versions" :key="v.commit" :version="v" />
  </ul>
</template>
