<script setup lang="ts">
// The board in columns, as the brick gives them, for every page that draws a board's cards: each column carries its states, each state
// its cards, each card what it is doing (its activity, ADR 0023), drawn by BaseCardTile. The Director moves no card: its handler
// does (ADR 0065). The state a card is born in
// offers the `start` slot, where the page puts its way to create one. The `limit` slot is where a page draws what holds a state's cards back: in the head of a column that has one state, in the head of each state of one that has several. The cards whose state is not the board's are apart. A card is
// folded to a line when the page says so (`dense`, or one by one), or by default when its state says so (`fold`, the board's). The routes are the page's: `cardTo` names a card's page,
// `sessionTo` a session's, by its id. The splits of the board (ADR 0069) are bands above the columns (BaseSplitBand), each from its first
// to its last column, on the rows `splitRows` gives them; a band links her parent card's page, on the board named by `board`. In a column,
// the sub-cards of a split stand together in a halo above the column's own cards (`CardColumn.groups`, BaseSplitGroup), the parent card
// first in a meta tile when she is there, else her ghost; a state whose sub-cards are in a halo (`grouped`) points up to it. Nothing folds.
// A card's handler is drawn as the agent `agents` gives for it (by the id its activity names), and a click on it emits `agent`.
import type { CardColumn, PlacedCard, TileAgent, TileWatch } from "../../utils/tile";
import type { CardSplit } from "../../utils/split";

const props = withDefaults(defineProps<{
  columns: CardColumn[]; strays: PlacedCard[]; busy: boolean; cardTo: (card: { board: string; id: number }) => string; sessionTo: (id: string) => string;
  now?: number; dense?: boolean; folded?: Record<number, boolean>; splits?: CardSplit[]; board?: string; watched?: Record<number, TileWatch>; agents?: Record<string, TileAgent>;
}>(), { now: 0, dense: false, folded: () => ({}), splits: () => [], board: "", watched: () => ({}), agents: () => ({}) });
const bands = computed(() => splitRows(props.splits, props.columns.map((c) => c.id)));
const splitOf = (parent: number) => props.splits.find((x) => x.parent === parent);
/** A column's groups in the order of the bands' rows (a group with no band last, by parent), so the top halo answers the top band. */
const groupsOf = (col: CardColumn) => {
  const row = (parent: number) => bands.value.find((b) => b.split.parent === parent)?.row ?? Infinity;
  return [...col.groups].sort((a, b) => row(a.parent) - row(b.parent) || a.parent - b.parent);
};
const toneOf = (parent: number) => bands.value.find((b) => b.split.parent === parent)?.tone ?? "family";
const emit = defineEmits<{ relaunch: [card: number]; fold: [card: number, to: boolean]; keeper: [card: number, by: string]; decide: [card: number]; agent: [id: string] }>();
const isFolded = (p: PlacedCard, byState = false) => props.folded[p.card.id] ?? (props.dense || byState);
/** Whether the state of a halo's card is folded by its board by default, and the state's name when the column has several. */
const stateOf = (col: CardColumn, p: PlacedCard) => col.states.find((s) => s.state === p.card.state);
/** The agent of a card's handler; its presence is the card's: at work only where a session of the card runs. */
const agentOf = (p: PlacedCard): TileAgent | null => {
  const a = props.agents[p.activity.handler_agent];
  return a && a.presence === "working" && !p.activity.active ? { ...a, presence: "quiet", state: "silencieux" } : (a ?? null);
};
const cardHandlerTo = (p: PlacedCard) => (p.activity.handler ? props.sessionTo(p.activity.handler) : "");
</script>

<template>
  <div class="columns" :data-split="splits.length > 0 || undefined" :style="{ '--sk-rows': bands.reduce((n, b) => Math.max(n, b.row + 1), 0) + 1, '--sk-cols': columns.length }" data-test="board-columns">
    <BaseSplitBand v-for="b in bands" :key="b.split.parent" :split="b.split" :to="cardTo({ board, id: b.split.parent })" :tone="b.tone"
                   :style="{ '--sk-row': b.row + 1, '--sk-from': b.from + 1, '--sk-to': b.to + 1 }" />
    <section v-for="col in columns" :key="col.id" class="columns__column" :data-test="`board-column-${col.id}`">
      <header class="columns__head">
        <b>{{ col.label }}</b>
        <span class="columns__head-end"><slot v-if="col.states.length === 1" name="limit" :state="col.states[0]!.state" /><span class="num">{{ col.count }}</span></span>
      </header>
      <BaseSplitGroup v-for="g in groupsOf(col)" :key="g.parent" :group="g" :split="splitOf(g.parent)" :to="cardTo({ board, id: g.parent })" :tone="toneOf(g.parent)">
        <template #default="{ placed: p }">
          <BaseCardTile :placed="p" :state="stateOf(col, p)?.label ?? ''" :labelled="col.states.length > 1" :meta="p.card.id === g.parent ? splitOf(g.parent) : undefined"
                        :now="now" :busy="busy" :folded="isFolded(p, stateOf(col, p)?.fold)" :to="cardTo(p.card)" :card-handler-to="cardHandlerTo(p)" :watch="watched[p.card.id]" :agent="agentOf(p)"
                        @relaunch="(card) => emit('relaunch', card)" @decide="(card) => emit('decide', card)" @keeper="(card, by) => emit('keeper', card, by)" @agent="(id) => emit('agent', id)" @fold="(card) => emit('fold', card, !isFolded(p, stateOf(col, p)?.fold))" />
        </template>
      </BaseSplitGroup>
      <div v-for="s in col.states" :key="s.state" class="columns__state" :data-test="`board-state-${s.state}`">
        <div v-if="col.states.length > 1 || s.label !== col.label" class="columns__state-head">
          <span>{{ s.label }}</span><small v-if="s.start">naissance</small>
          <slot v-if="col.states.length > 1" name="limit" :state="s.state" />
        </div>
        <slot v-if="s.start" name="start" />
        <BaseCardTile v-for="p in s.cards" :key="p.card.id" :placed="p" :state="s.label" :now="now" :busy="busy" :folded="isFolded(p, s.fold)"
                      :to="cardTo(p.card)" :card-handler-to="cardHandlerTo(p)" :watch="watched[p.card.id]" :agent="agentOf(p)"
                      @relaunch="(card) => emit('relaunch', card)" @decide="(card) => emit('decide', card)" @keeper="(card, by) => emit('keeper', card, by)" @agent="(id) => emit('agent', id)" @fold="(card) => emit('fold', card, !isFolded(p, s.fold))" />
        <p v-if="col.states.length > 1 && s.grouped > 0" class="columns__state-empty" data-kind="above" data-test="split-above">{{ s.grouped }} plus haut, avec {{ s.grouped > 1 ? "leur mère" : "sa mère" }}</p>
        <p v-else-if="!s.cards.length && !s.grouped" class="columns__state-empty">—</p>
      </div>
    </section>
  </div>
  <section v-if="strays.length" class="columns__strays" data-test="board-strays">
    <h2>Hors de leur chemin</h2>
    <p>Ces cartes sont à un état que leur type ne traverse pas (ou que le board ne déclare plus), ou leur type n'est plus déclaré : le Steward du board les replace, ou changez leur type depuis leur page.</p>
    <BaseCardTile v-for="p in strays" :key="p.card.id" :placed="p" :state="p.card.state || 'sans état'" stray :now="now" :busy="busy" :folded="isFolded(p)"
                  :to="cardTo(p.card)" :card-handler-to="cardHandlerTo(p)" :watch="watched[p.card.id]" :agent="agentOf(p)"
                  @relaunch="(card) => emit('relaunch', card)" @decide="(card) => emit('decide', card)" @keeper="(card, by) => emit('keeper', card, by)" @agent="(id) => emit('agent', id)" @fold="(card) => emit('fold', card, !isFolded(p))" />
  </section>
</template>
