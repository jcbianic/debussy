<script setup lang="ts">
import type { Owners } from "../../../../../app/utils/owner";
import type { BoardVersionView } from "../../utils/boardVersions";

const props = defineProps<{ versions: readonly BoardVersionView[]; owners: Owners }>();
const authored = computed(() => props.versions.some((v) => v.authors.length));   // while none has an author, there is no column for them
</script>

<template>
  <ul class="table-wrap board-versions" role="list" :aria-label="$t('board.versions.list')" :data-authored="authored || undefined" data-test="board-versions">
    <BoardVersion v-for="v in versions" :key="v.commit" :version="v" :owners="owners" :authored="authored" />
  </ul>
</template>
