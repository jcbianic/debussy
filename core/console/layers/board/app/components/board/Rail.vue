<script setup lang="ts">
// The rail of a board, beside its cards and on its definition's page: where its definition is (a link, unless it is the page one is on),
// what its page does not say (how late a card waits for the Director, which the page of its definition says in its section Activité; who watches its cards, the guard included, is the Veille's, a fold of the page's rail).
// The posts held are the section Postes of its definition's page (a post is filled from there, never from the team's list). Its steward is the rail's head (StewardRail). Presenter.
import type { BoardDetail } from "../../utils/boards";
const { shortTime } = useFormat();
const { t } = useI18n();

const props = defineProps<{ detail: BoardDetail; here?: boolean }>();
const board = computed(() => props.detail.board);
const facts = computed(() => [
  { label: t("board.rail.definition"), value: shortTime(board.value.updated_at) },
  ...(board.value.activity.late && !props.here ? [{ label: t("board.rail.late"), value: t("board.rail.lateText", { n: board.value.activity.late }) }] : []),
]);
</script>

<template>
  <BaseFold name="board-rail-definition" :title="t('board.rail.definition')" icon="i-lucide-kanban">
    <p v-if="!here" class="board-none"><NuxtLink :to="boardConfigPath(board.id)" class="board-link" data-test="board-definition-link">{{ t('board.rail.see') }}</NuxtLink></p>
    <BaseFacts :facts="facts" data-test="board-facts" />
  </BaseFold>
  <BaseFold v-if="detail.clones.length" name="board-rail-clone" :title="t('board.rail.clone')" icon="i-lucide-git-branch" :count="detail.clones.length">
    <p class="board-none"><NuxtLink :to="boardClonePath(board.id)" class="board-link" data-test="board-clone-link">{{ t('board.rail.cloneSee') }}</NuxtLink></p>
  </BaseFold>
  <BaseFold v-if="board.recipes.length" name="board-rail-recipes" :title="t('board.rail.recipes')" icon="i-lucide-scroll-text" :count="board.recipes.length">
    <BoardRecipes :recipes="board.recipes" />
  </BaseFold>
</template>
