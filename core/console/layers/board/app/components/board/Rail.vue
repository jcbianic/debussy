<script setup lang="ts">
// The rail of a board, beside its cards and on its definition's page: where its definition is (a link, unless it is the page one is on),
// what its page does not say (how late a card waits for the Director, who watches its cards), and, on its definition's page, the agents that hold a post of it,
// in a fold that starts folded (its page's rail has them as the recruits). Its steward is the rail's head (StewardRail). Presenter.
import type { BoardDetail } from "../../utils/boards";

const props = defineProps<{ detail: BoardDetail; here?: boolean }>();
const board = computed(() => props.detail.board);
const facts = computed(() => [
  { label: "Définition", value: shortTime(board.value.updated_at) },
  ...(board.value.activity.late ? [{ label: "Retard", value: `après ${board.value.activity.late} min d'attente du Directeur` }] : []),
  ...(board.value.watch
    ? [{ label: "Garde", value: `${board.value.watch.steward.agents.map((x) => x.agent).join(", ")} : ${board.value.watch.pool} carte${board.value.watch.pool > 1 ? 's' : ''} chacun, arrêtée après ${board.value.watch.stalled} min` }]
    : []),
]);
const agents = computed(() => boardAgents(board.value));
const agentsOpen = ref(false);
</script>

<template>
  <BaseFold title="Définition" icon="i-lucide-kanban">
    <p v-if="!here" class="board-none"><NuxtLink :to="boardConfigPath(board.id)" class="board-link" data-test="board-definition-link">Voir la définition</NuxtLink></p>
    <BaseFacts :facts="facts" data-test="board-facts" />
  </BaseFold>
  <BaseFold v-if="here && agents.length" v-model:open="agentsOpen" title="Agents du board" icon="i-lucide-users" :count="agents.length">
    <ul class="board-agents" data-test="board-agents">
      <li v-for="a in agents" :key="a.agent">
        <NuxtLink :to="agentPath(a.agent)" class="board-link">{{ a.agent }}</NuxtLink>
        <small>{{ a.functions.join(", ") }}</small>
      </li>
    </ul>
  </BaseFold>
</template>
