<script setup lang="ts">
// The rail of a board, beside its cards and on its definition's page: where its definition is (a link, unless it is the page one is on),
// what its page does not say (how late a card waits for the Director, who watches its cards), and, on its definition's page, the agents that hold a post of it,
// in a fold that starts folded (its page's rail has them as the recruits). Its master is the rail's head (MasterRail). When the board
// declares a watch and the page has read it (`watch`), a fold « Garde » lists each task master with the cards it keeps: the card, where
// it stands, the try n of N, since when, whether the Director is asked; and the stalled cards nobody was told of yet. Presenter.
import type { BoardDetail, BoardWatch } from "../../utils/boards";

const props = defineProps<{ detail: BoardDetail; here?: boolean; watch?: BoardWatch | null }>();
const kept = computed(() => (props.watch?.keepers ?? []).reduce((n, k) => n + k.cards.length, 0));
const board = computed(() => props.detail.board);
const facts = computed(() => [
  { label: "Définition", value: shortTime(board.value.updated_at) },
  ...(board.value.activity.late ? [{ label: "Retard", value: `après ${board.value.activity.late} min d'attente du Directeur` }] : []),
  ...(board.value.watch
    ? [{ label: "Garde", value: `${board.value.watch.master.agents.map((x) => x.agent).join(", ")} : ${board.value.watch.pool} carte${board.value.watch.pool > 1 ? 's' : ''} chacun, arrêtée après ${board.value.watch.stalled} min` }]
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
  <BaseFold v-if="board.watch && watch" title="Garde" icon="i-lucide-shield-check" :count="kept">
    <div data-test="board-watch">
      <section v-for="k in watch.keepers" :key="k.name" class="board-watch__keeper" data-test="board-watch-keeper">
        <b>{{ k.name }}</b>
        <small v-if="!k.cards.length">ne garde aucune carte</small>
        <ul v-else class="board-watch__cards">
          <li v-for="c in k.cards" :key="c.id" data-test="board-watch-card">
            <NuxtLink :to="boardCardPath(board.id, c.id)" class="board-link">{{ c.title }}</NuxtLink>
            <small>{{ c.state }} · arrêtée depuis {{ shortTime(c.since) }}</small>
            <small>{{ c.told_at ? `essai ${c.n}/${c.tries}, signalée ${shortTime(c.told_at)}` : "pas encore signalée" }}<template v-if="c.asks"> · le Directeur est interrogé</template></small>
          </li>
        </ul>
      </section>
      <p v-if="watch.unsaid.length" class="board-watch__unsaid" data-test="board-watch-unsaid">{{ watch.unsaid.length }} carte{{ watch.unsaid.length > 1 ? "s" : "" }} arrêtée{{ watch.unsaid.length > 1 ? "s" : "" }}, pas encore signalée{{ watch.unsaid.length > 1 ? "s" : "" }}</p>
    </div>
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
