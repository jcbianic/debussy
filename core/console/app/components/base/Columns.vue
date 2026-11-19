<script setup lang="ts">
// The board in columns, as the brick gives them, for every page that draws a board's cards: each column carries its states, each state
// its cards, each card what it is doing (its activity, ADR 0023), drawn by BaseCardTile. The Director moves no card: its orchestrator
// does (ADR 0065). The state a card is born in
// offers the `start` slot, where the page puts its way to create one. The `limit` slot is where a page draws what holds a state's cards back: in the head of a column that has one state, in the head of each state of one that has several. The cards whose state is not the board's are apart. A card is
// folded to a line when the page says so (`dense`, or one by one), or by default when its state says so (`fold`, the board's). The routes are the page's: `cardTo` names a card's page,
// `sessionTo` a session's, by its id. The splits of the board (ADR 0068) are bands above the columns (BaseSplitBand), each from its first
// to its last column, on the rows `splitRows` gives them; a band links her parent card's page, on the board named by `board`.
import type { CardColumn, PlacedCard } from "../../utils/tile";
import type { CardSplit } from "../../utils/split";

const props = withDefaults(defineProps<{
  columns: CardColumn[]; strays: PlacedCard[]; busy: boolean; cardTo: (card: { board: string; id: number }) => string; sessionTo: (id: string) => string;
  now?: number; dense?: boolean; folded?: Record<number, boolean>; splits?: CardSplit[]; board?: string;
}>(), { now: 0, dense: false, folded: () => ({}), splits: () => [], board: "" });
const bands = computed(() => {
  const rows = splitRows(props.splits, props.columns.map((c) => c.id));
  // Open below: no band lower than it spans one of its columns.
  return rows.map((r) => ({ ...r, open: !rows.some((o) => o.row > r.row && o.from <= r.to && o.to >= r.from) }));
});
const emit = defineEmits<{ relaunch: [card: number]; fold: [card: number, to: boolean] }>();
const isFolded = (p: PlacedCard, byState = false) => props.folded[p.card.id] ?? (props.dense || byState);
const orchestratorTo = (p: PlacedCard) => (p.activity.orchestrator ? props.sessionTo(p.activity.orchestrator) : "");
</script>

<template>
  <div class="columns" :style="{ '--sk-rows': bands.reduce((n, b) => Math.max(n, b.row + 1), 0) + 1, '--sk-cols': columns.length }" data-test="board-columns">
    <BaseSplitBand v-for="b in bands" :key="b.split.parent" :split="b.split" :to="cardTo({ board, id: b.split.parent })" :tone="b.tone" :open="b.open"
                   :style="{ '--sk-row': b.row + 1, '--sk-from': b.from + 1, '--sk-to': b.to + 1 }" />
    <section v-for="col in columns" :key="col.id" class="columns__column" :data-test="`board-column-${col.id}`">
      <header class="columns__head">
        <b>{{ col.label }}</b>
        <span class="columns__head-end"><slot v-if="col.states.length === 1" name="limit" :state="col.states[0]!.state" /><span class="num">{{ col.count }}</span></span>
      </header>
      <div v-for="s in col.states" :key="s.state" class="columns__state" :data-test="`board-state-${s.state}`">
        <div v-if="col.states.length > 1 || s.label !== col.label" class="columns__state-head">
          <span>{{ s.label }}</span><small v-if="s.start">naissance</small>
          <slot v-if="col.states.length > 1" name="limit" :state="s.state" />
        </div>
        <slot v-if="s.start" name="start" />
        <BaseCardTile v-for="p in s.cards" :key="p.card.id" :placed="p" :state="s.label" :now="now" :busy="busy" :folded="isFolded(p, s.fold)"
                      :to="cardTo(p.card)" :orchestrator-to="orchestratorTo(p)"
                      @relaunch="(card) => emit('relaunch', card)" @fold="(card) => emit('fold', card, !isFolded(p, s.fold))" />
        <p v-if="!s.cards.length" class="columns__state-empty">—</p>
      </div>
    </section>
  </div>
  <section v-if="strays.length" class="columns__strays" data-test="board-strays">
    <h2>Hors de leur chemin</h2>
    <p>Ces cartes sont à un état que leur type ne traverse pas (ou que le board ne déclare plus), ou leur type n'est plus déclaré : le master du board les replace, ou changez leur type depuis leur page.</p>
    <BaseCardTile v-for="p in strays" :key="p.card.id" :placed="p" :state="p.card.state || 'sans état'" stray :now="now" :busy="busy" :folded="isFolded(p)"
                  :to="cardTo(p.card)" :orchestrator-to="orchestratorTo(p)"
                  @relaunch="(card) => emit('relaunch', card)" @fold="(card) => emit('fold', card, !isFolded(p))" />
  </section>
</template>
