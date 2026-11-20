<script setup lang="ts">
// The rail of a board, beside its cards and on its definition's page: where its definition is (a link, unless it is the page one is on),
// what its page does not say (how late a card waits for the Director; who watches its cards is the Veille's, above the columns; when the board declares a watch and the page has read it (`watch`), a fold « Garde » lists each task steward with the cards it keeps and the stalled cards nobody was told of yet), and, on its definition's page, the agents that hold a post of it,
// in a fold that starts folded (its page's rail has them as the recruits). Its steward is the rail's head (StewardRail). Presenter.
import type { BoardDetail, BoardWatch } from "../../utils/boards";
const { shortTime } = useFormat();
const { t } = useI18n();

const props = defineProps<{ detail: BoardDetail; here?: boolean; watch?: BoardWatch | null }>();
const kept = computed(() => (props.watch?.keepers ?? []).reduce((n, k) => n + k.cards.length, 0));
const board = computed(() => props.detail.board);
const facts = computed(() => [
  { label: t("board.rail.definition"), value: shortTime(board.value.updated_at) },
  ...(board.value.activity.late ? [{ label: t("board.rail.late"), value: t("board.rail.lateText", { n: board.value.activity.late }) }] : []),
]);
const agents = computed(() => boardAgents(board.value));
const agentsOpen = ref(false);
</script>

<template>
  <BaseFold :title="t('board.rail.definition')" icon="i-lucide-kanban">
    <p v-if="!here" class="board-none"><NuxtLink :to="boardConfigPath(board.id)" class="board-link" data-test="board-definition-link">{{ t('board.rail.see') }}</NuxtLink></p>
    <BaseFacts :facts="facts" data-test="board-facts" />
  </BaseFold>
  <BaseFold v-if="board.watch && watch" :title="t('board.rail.watch')" icon="i-lucide-shield-check" :count="kept">
    <div data-test="board-watch">
      <section v-for="k in watch.keepers" :key="k.name" class="board-watch__keeper" data-test="board-watch-keeper">
        <b>{{ k.name }}</b>
        <small v-if="!k.cards.length">{{ t('board.rail.keepsNone') }}</small>
        <ul v-else class="board-watch__cards">
          <li v-for="c in k.cards" :key="c.id" data-test="board-watch-card">
            <NuxtLink :to="boardCardPath(board.id, c.id)" class="board-link">{{ c.title }}</NuxtLink>
            <small>{{ t('board.rail.stalledSince', { state: c.state, since: shortTime(c.since) }) }}</small>
            <small>{{ c.told_at ? t('board.rail.tried', { n: c.n, tries: c.tries, at: shortTime(c.told_at) }) : t('board.rail.notTold') }}<template v-if="c.asks"> · {{ t('board.rail.asks') }}</template></small>
          </li>
        </ul>
      </section>
      <p v-if="watch.unsaid.length" class="board-watch__unsaid" data-test="board-watch-unsaid">{{ t('board.rail.unsaid', watch.unsaid.length) }}</p>
    </div>
  </BaseFold>
  <BaseFold v-if="here && agents.length" v-model:open="agentsOpen" :title="t('board.rail.agents')" icon="i-lucide-users" :count="agents.length">
    <ul class="board-agents" data-test="board-agents">
      <li v-for="a in agents" :key="a.agent">
        <NuxtLink :to="agentPath(a.agent)" class="board-link">{{ a.agent }}</NuxtLink>
        <small>{{ a.functions.join(", ") }}</small>
      </li>
    </ul>
  </BaseFold>
</template>
