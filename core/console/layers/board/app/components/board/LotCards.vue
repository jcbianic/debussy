<script setup lang="ts">
// The cards of a lot by column, then by state (card 598): a list per column, never a second kanban. The domain grouped them; this draws them. A card that waits for the Director
// and a delivered one are marked from what the read says (`awaited`, `outcome`); the sub-cards of a group sit under their parent, as the column's count counts them; an end
// state gives its first cards and a link to the board's page of that state under the same lot. A card that arrived since the last read is marked, never at the first
// (card 635). Presenter: it is given the columns, nothing read.
import type { BoardCards } from "../../utils/boards";

type Column = BoardCards["columns"][number];
type Placed = Column["states"][number]["cards"][number];

const props = defineProps<{ board: string; lot: string; columns: readonly Column[]; failure: string; read: boolean }>();
const { t } = useI18n();
const rank = (c: Placed) => t("board.line.rank", { rank: c.card.id });
const ids = computed(() => props.columns.flatMap((c) => [...c.states.flatMap((s) => s.cards), ...c.groups.flatMap((g) => g.cards)]).map((p) => p.card.id));
const arrived = ref(new Set<number>());
let last: Set<number> | null = null;
watch(() => [props.read, ids.value] as const, ([read, now]) => {
  if (last && read) { const fresh = now.filter((id) => !last!.has(id)); if (fresh.length) arrived.value = new Set(fresh); }
  last = read ? new Set(now) : null;
}, { immediate: true });
const mark = (p: Placed) => (arrived.value.has(p.card.id) ? "" : undefined);
</script>

<template>
  <section class="board-lotcards" :aria-label="t('board.lotPage.cards')" data-test="board-lotcards">
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="lot-cards-error">{{ failure }}</BaseNotice>
    <p v-else-if="!read" class="board-none" data-test="lot-cards-loading">{{ t('board.lotPage.loading') }}</p>
    <p v-else-if="!columns.some((c) => c.count)" class="board-none" data-test="lot-cards-none">{{ t('board.lotPage.none') }}</p>
    <template v-else>
      <details v-for="c in columns" :key="c.id" class="board-lotcards__column" open :data-column="c.id" data-test="lot-column">
        <summary><h3>{{ c.label }}</h3> <span class="num">{{ c.count }}</span></summary>
        <section v-for="s in c.states.filter((x) => x.cards.length)" :key="s.state" class="board-lotcards__state" :data-state="s.state" data-test="lot-state">
          <h4>{{ s.label }} <span class="num">{{ s.total }}</span></h4>
          <ul>
            <li v-for="p in s.cards" :key="p.card.id">
              <NuxtLink :to="cardPath(p.card)" class="board-lotcards__card" :data-new="mark(p)" data-test="lot-card">
                <span class="num">{{ rank(p) }}</span><span class="board-lotcards__title">{{ p.card.title }}</span>
                <BasePill v-if="p.awaited.length" tone="active">{{ t('board.lotPage.awaits') }}</BasePill>
                <BasePill v-else-if="p.outcome" tone="ok" outline>{{ t('board.lotPage.delivered') }}</BasePill>
              </NuxtLink>
            </li>
          </ul>
          <NuxtLink v-if="s.end && s.total > s.cards.length" :to="boardStatePath(board, s.state, '', '', lot)" class="board-lotcards__more" data-test="lot-more">{{ t('board.lotPage.more', { n: s.total }) }}</NuxtLink>
        </section>
        <section v-for="g in c.groups" :key="g.parent" class="board-lotcards__state" data-test="lot-group">
          <h4>{{ t('board.line.rank', { rank: g.parent }) }} <span class="num">{{ g.cards.length }}</span></h4>
          <ul>
            <li v-for="p in g.cards" :key="p.card.id">
              <NuxtLink :to="cardPath(p.card)" class="board-lotcards__card" :data-new="mark(p)" data-test="lot-card">
                <span class="num">{{ rank(p) }}</span><span class="board-lotcards__title">{{ p.card.title }}</span>
                <BasePill v-if="p.awaited.length" tone="active">{{ t('board.lotPage.awaits') }}</BasePill>
                <BasePill v-else-if="p.outcome" tone="ok" outline>{{ t('board.lotPage.delivered') }}</BasePill>
              </NuxtLink>
            </li>
          </ul>
        </section>
      </details>
      <NuxtLink :to="`${boardPath(board)}${boardFilterQuery('', '', lot)}`" class="board-lotcards__board" data-test="lot-on-board">{{ t('board.lotPage.onBoard') }}</NuxtLink>
    </template>
  </section>
</template>
