<script setup lang="ts">
// The rail of a board, beside its cards and on its definition's page: where its definition is (a link, unless it is the page one is on),
// what its page does not say (how late a card waits for the Director; who watches its cards, the guard included, is the Veille's, a fold of the page's rail), and, on its definition's page,
// the posts held, in a fold called « Postes » that starts folded: each holder with the posts it holds, as the brick labels them (its page's rail has the whole team in the header's popover).
// A post is filled from this page, never from the team's list. Its steward is the rail's head (StewardRail). Presenter.
import type { BoardDetail, BoardRecruit } from "../../utils/boards";
const { shortTime } = useFormat();

const props = defineProps<{ detail: BoardDetail; here?: boolean; recruits?: BoardRecruit[] }>();
const board = computed(() => props.detail.board);
const facts = computed(() => [
  { label: "Définition", value: shortTime(board.value.updated_at) },
  ...(board.value.activity.late ? [{ label: "Retard", value: `après ${board.value.activity.late} min d'attente du Directeur` }] : []),
]);
const holders = computed(() => (props.recruits ?? []).filter((r) => r.posts.length));
const agentsOpen = ref(false);
</script>

<template>
  <BaseFold title="Définition" icon="i-lucide-kanban">
    <p v-if="!here" class="board-none"><NuxtLink :to="boardConfigPath(board.id)" class="board-link" data-test="board-definition-link">Voir la définition</NuxtLink></p>
    <BaseFacts :facts="facts" data-test="board-facts" />
  </BaseFold>
  <BaseFold v-if="here && holders.length" v-model:open="agentsOpen" title="Postes" icon="i-lucide-briefcase" :count="holders.length">
    <ul class="board-agents" data-test="board-agents">
      <li v-for="r in holders" :key="r.agent">
        <NuxtLink :to="agentPath(r.agent)" class="board-link">{{ r.agent_name }}</NuxtLink>
        <small>{{ r.posts.join(", ") }}</small>
      </li>
    </ul>
  </BaseFold>
</template>
