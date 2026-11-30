<script setup lang="ts">
// The rail of a board's own page, beside its cards: where its definition is (a link to its page, which says the rest: its settings, its recipes, its posts), when the active one dates from, and
// what its page does not say (how late a card waits for the Director). Its steward is the rail's head (StewardRail). Presenter.
import type { BoardDetail } from "../../utils/boards";
const { shortTime } = useFormat();
const { t } = useI18n();

const props = defineProps<{ detail: BoardDetail }>();
const board = computed(() => props.detail.board);
const facts = computed(() => [
  { label: t("board.rail.definition"), value: shortTime(board.value.updated_at) },
  ...(board.value.activity.late ? [{ label: t("board.rail.late"), value: t("board.rail.lateText", { n: board.value.activity.late }) }] : []),
]);
</script>

<template>
  <BaseFold name="board-rail-definition" :title="t('board.rail.definition')" icon="i-lucide-kanban">
    <p class="board-none"><NuxtLink :to="boardConfigPath(board.id)" class="board-link" data-test="board-definition-link">{{ t('board.rail.see') }}</NuxtLink></p>
    <BaseFacts :facts="facts" data-test="board-facts" />
  </BaseFold>
  <BaseFold v-if="detail.clones.length" name="board-rail-clone" :title="t('board.rail.clone')" icon="i-lucide-git-branch" :count="detail.clones.length">
    <p class="board-none"><NuxtLink :to="boardClonePath(board.id)" class="board-link" data-test="board-clone-link">{{ t('board.rail.cloneSee') }}</NuxtLink></p>
  </BaseFold>
</template>
