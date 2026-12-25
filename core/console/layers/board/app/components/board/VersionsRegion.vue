<script setup lang="ts">
// the versions of a board, or why there is none; it reads the history alone, so it shows though the definition no longer reads
const props = defineProps<{ board: string; updated: string }>();
const { data, error } = useBoardVersions(() => props.board, () => props.updated);
const tongue = useTongue();
const absent = computed(() => data.value?.absent);
</script>

<template>
  <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug" data-test="board-versions-absent">{{ $t('board.versions.unread', { why: errorText(error, tongue) }) }}</BaseNotice>
  <BaseNotice v-else-if="absent === 'no_repository'" tone="info" icon="i-lucide-folder-x" data-test="board-versions-absent">{{ $t('board.versions.noRepository') }}</BaseNotice>
  <BaseNotice v-else-if="absent === 'never_committed'" tone="info" icon="i-lucide-file-plus" data-test="board-versions-absent">{{ $t('board.versions.neverCommitted') }}</BaseNotice>
  <template v-else-if="data">
    <p class="board-legend board-versions__count"><span class="board-legend__item num" data-test="board-versions-count"><UIcon name="i-lucide-history" class="icon-s" />{{ $t('board.versions.count', { n: data.versions.length }, data.versions.length) }}</span></p>
    <BoardVersions :versions="data.versions" />
  </template>
</template>
