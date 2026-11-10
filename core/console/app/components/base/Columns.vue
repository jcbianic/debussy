<script setup lang="ts">
// The board in columns, as the brick gives them, for every page that draws a board's cards: each column carries its states, each state
// its cards, each card its moves, judged by its board, and what it is doing (its activity, ADR 0023), drawn by BaseCardTile. A card is
// moved by dragging it onto another state; a state the board refuses it does not take it, and says why. The state a card is born in
// offers the `start` slot, where the page puts its way to create one. The `limit` slot is where a page draws what holds a state's cards back: in the head of a column that has one state, in the head of each state of one that has several. The cards whose state is not the board's are apart. A card is
// folded to a line when the page says so (`dense`, or one by one), or by default when its state says so (`fold`, the board's). The routes are the page's: `cardTo` names a card's page,
// `sessionTo` a session's, by its id.
import type { CardColumn, PlacedCard } from "../../utils/tile";

const props = withDefaults(defineProps<{
  columns: CardColumn[]; strays: PlacedCard[]; busy: boolean; cardTo: (card: PlacedCard["card"]) => string; sessionTo: (id: string) => string;
  now?: number; dense?: boolean; folded?: Record<number, boolean>;
}>(), { now: 0, dense: false, folded: () => ({}) });
const emit = defineEmits<{ move: [card: number, to: string]; relaunch: [card: number]; fold: [card: number, to: boolean] }>();
const over = ref("");
const dragged = ref<PlacedCard | null>(null);
const refusal = (to: string) => (dragged.value ? tileRefusal(dragged.value, to) : "");
const isFolded = (p: PlacedCard, byState = false) => props.folded[p.card.id] ?? (props.dense || byState);
const orchestratorTo = (p: PlacedCard) => (p.activity.orchestrator ? props.sessionTo(p.activity.orchestrator) : "");

function drag(e: DragEvent, p: PlacedCard) { dragged.value = p; e.dataTransfer?.setData("text/plain", String(p.card.id)); }
function allow(e: DragEvent, to: string) { if (!refusal(to)) { e.preventDefault(); over.value = to; } }
function drop(to: string) {
  const p = dragged.value;
  over.value = "";
  dragged.value = null;
  if (p && p.card.state !== to && !tileRefusal(p, to)) emit("move", p.card.id, to);
}
</script>

<template>
  <div class="columns" data-test="board-columns">
    <section v-for="col in columns" :key="col.id" class="columns__column" :data-test="`board-column-${col.id}`">
      <header class="columns__head">
        <b>{{ col.label }}</b>
        <span class="columns__head-end"><slot v-if="col.states.length === 1" name="limit" :state="col.states[0]!.state" /><span class="num">{{ col.count }}</span></span>
      </header>
      <div v-for="s in col.states" :key="s.state" class="columns__state" :data-over="over === s.state || undefined" :data-refused="refusal(s.state) ? true : undefined"
           :data-test="`board-state-${s.state}`" @dragover="allow($event, s.state)" @dragleave="over = ''" @drop.prevent="drop(s.state)">
        <div v-if="col.states.length > 1 || s.label !== col.label" class="columns__state-head">
          <span>{{ s.label }}</span><small v-if="s.start">naissance</small>
          <slot v-if="col.states.length > 1" name="limit" :state="s.state" />
        </div>
        <slot v-if="s.start" name="start" />
        <p v-if="refusal(s.state)" class="columns__state-refused" data-test="board-state-refused">{{ refusal(s.state) }}</p>
        <BaseCardTile v-for="p in s.cards" :key="p.card.id" :placed="p" :state="s.label" :now="now" :busy="busy" :folded="isFolded(p, s.fold)"
                      :to="cardTo(p.card)" :orchestrator-to="orchestratorTo(p)" draggable="true" @dragstart="drag($event, p)" @dragend="dragged = null"
                      @relaunch="(card) => emit('relaunch', card)" @fold="(card) => emit('fold', card, !isFolded(p, s.fold))" />
        <p v-if="!s.cards.length" class="columns__state-empty">—</p>
      </div>
    </section>
  </div>
  <section v-if="strays.length" class="columns__strays" data-test="board-strays">
    <h2>Hors de leur chemin</h2>
    <p>Ces cartes sont à un état que leur type ne traverse pas (ou que le board ne déclare plus), ou leur type n'est plus déclaré : le master du board les replace ; renvoyez-les vers un état de leur chemin, ou changez leur type depuis leur page.</p>
    <BaseCardTile v-for="p in strays" :key="p.card.id" :placed="p" :state="p.card.state || 'sans état'" stray :now="now" :busy="busy" :folded="isFolded(p)"
                  :to="cardTo(p.card)" :orchestrator-to="orchestratorTo(p)" draggable="true" @dragstart="drag($event, p)" @dragend="dragged = null"
                  @relaunch="(card) => emit('relaunch', card)" @fold="(card) => emit('fold', card, !isFolded(p))" />
  </section>
</template>
