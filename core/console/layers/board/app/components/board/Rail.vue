<script setup lang="ts">
// The rail of a board, beside its cards and on its definition's page (`here`): where its definition is (a link, unless it is the page one is on), when the active one dates from, how its file stands (on its definition's page),
// what its page does not say (how late a card waits for the Director), and, on its definition's page, the posts held, in a fold called « Postes » that starts folded: each holder with the posts it holds, as the brick labels them
// (its page's rail has the whole team in the header's popover). A post is filled from this page, never from the team's list. Its recipes are a section of the definition's page, not the rail's. Its steward is the rail's head (StewardRail). Presenter.
import type { BoardDetail, BoardFile } from "../../utils/boards";
import type { BoardRecruit } from "../../utils/boardTeam";
const { shortTime } = useFormat();
const { t } = useI18n();
const tongue = useTongue();

const props = defineProps<{ detail: BoardDetail; here?: boolean; recruits?: readonly BoardRecruit[]; file?: BoardFile | null }>();
const board = computed(() => props.detail.board);
const facts = computed(() => [
  { label: t("board.rail.definition"), value: shortTime(board.value.updated_at) },
  ...(props.here && props.file ? [{ label: t("board.rail.file"), value: boardFileText(props.file, tongue.value) }] : []),
  ...(board.value.activity.late ? [{ label: t("board.rail.late"), value: t("board.rail.lateText", { n: board.value.activity.late }) }] : []),
]);
const holders = computed(() => (props.recruits ?? []).filter((r) => r.posts.length));
const agentsOpen = ref(false);
const definitionOpen = ref(!props.here);   // on its definition's page the folds start folded, the workflow's facts above them
const cloneOpen = ref(!props.here);
const repositories = computed(() => board.value.repositories);
</script>

<template>
  <BaseFold v-model:open="definitionOpen" name="board-rail-definition" :title="t('board.rail.definition')" icon="i-lucide-kanban">
    <p v-if="!here" class="board-none"><NuxtLink :to="boardConfigPath(board.id)" class="board-link" data-test="board-definition-link">{{ t('board.rail.see') }}</NuxtLink></p>
    <BaseFacts :facts="facts" data-test="board-facts" />
  </BaseFold>
  <BaseFold v-if="here && holders.length" v-model:open="agentsOpen" name="board-rail-posts" :title="t('board.rail.posts')" icon="i-lucide-briefcase" :count="holders.length">
    <ul class="board-agents" data-test="board-agents">
      <li v-for="r in holders" :key="r.agent">
        <NuxtLink :to="agentPath(r.agent)" class="board-link">{{ r.agent_name }}</NuxtLink>
        <BaseRole :title="r.title" :description="r.description" />
        <small>{{ r.posts.join(", ") }}</small>
      </li>
    </ul>
  </BaseFold>
  <BaseFold v-if="detail.clones.length || repositories.length" v-model:open="cloneOpen" name="board-rail-clone" :title="t('board.rail.clone')" icon="i-lucide-git-branch" :count="detail.clones.length || undefined">
    <ul v-if="repositories.length" class="board-agents" data-test="board-repositories">
      <li v-for="r in repositories" :key="r.id"><span>{{ r.repository }}</span></li>
    </ul>
    <p v-if="detail.clones.length" class="board-none"><NuxtLink :to="boardClonePath(board.id)" class="board-link" data-test="board-clone-link">{{ t('board.rail.cloneSee') }}</NuxtLink></p>
  </BaseFold>
</template>
