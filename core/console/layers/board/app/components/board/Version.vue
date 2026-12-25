<script setup lang="ts">
import type { BoardVersionView } from "../../utils/boardVersions";

defineProps<{ version: BoardVersionView }>();
const { shortTime, dayTime } = useFormat();
const open = ref(false);
</script>

<template>
  <li data-test="board-version">
    <BaseDisclosure v-model:open="open" dense>
      <template #label>
        <span class="board-version__at num" :title="dayTime(version.at)">{{ shortTime(version.at) }}</span>
        <span class="board-version__said">
          <span class="board-version__text">{{ version.subject }}</span>
          <BasePill v-if="version.created" outline data-test="board-version-created">{{ $t('board.versions.created') }}</BasePill>
        </span>
        <span class="board-version__delta num">
          <span :data-kind="version.added ? 'add' : undefined" :data-zero="version.added ? undefined : ''">+{{ version.added }}</span>
          <span :data-kind="version.removed ? 'del' : undefined" :data-zero="version.removed ? undefined : ''">−{{ version.removed }}</span>
        </span>
      </template>
      <p class="board-version__facts">
        <span :title="$t('board.versions.commit')"><UIcon name="i-lucide-git-commit-horizontal" class="icon-m" /><span class="mono">{{ version.commit }}</span></span>
      </p>
      <div v-if="version.body" class="board-version__why"><BaseMarkdown :text="version.body" /></div>
      <BaseClamp v-if="version.lines.length"><BaseDiff :lines="version.lines" class="board-version__diff" /></BaseClamp>
    </BaseDisclosure>
  </li>
</template>
