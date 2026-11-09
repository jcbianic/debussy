<script setup lang="ts">
// The board in columns, as the brick gives them: each column carries its states, each state its cards, each card its moves, judged by its
// board, and what it is doing (its activity, ADR 0023), drawn by BoardCard. A card is moved by dragging it onto another state, or through
// its « déplacer vers » menu; a state the board refuses it is greyed out in the menu, and does not take it when it is dragged there: it
// says why. The lane of the state a card is born in offers the `start` slot, where the page puts its way to create one. The cards whose
// state is not the board's are apart. A card is folded to a line when the page says so (`dense`, or one by one).
import type { BoardColumn, BoardPlaced } from "../../utils/boards";

const props = withDefaults(defineProps<{
  columns: BoardColumn[]; strays: BoardPlaced[]; busy: boolean; now?: number; dense?: boolean; folded?: Record<number, boolean>;
}>(), { now: 0, dense: false, folded: () => ({}) });
const emit = defineEmits<{ move: [card: number, to: string]; relaunch: [card: number]; fold: [card: number] }>();
const over = ref("");
const dragged = ref<BoardPlaced | null>(null);
const refusal = (to: string) => (dragged.value ? boardRefusal(dragged.value, to) : "");
const isFolded = (p: BoardPlaced) => props.folded[p.card.id] ?? props.dense;

function drag(e: DragEvent, p: BoardPlaced) { dragged.value = p; e.dataTransfer?.setData("text/plain", String(p.card.id)); }
function allow(e: DragEvent, to: string) { if (!refusal(to)) { e.preventDefault(); over.value = to; } }
function drop(to: string) {
  const p = dragged.value;
  over.value = "";
  dragged.value = null;
  if (p && p.card.state !== to && !boardRefusal(p, to)) emit("move", p.card.id, to);
}
</script>

<template>
  <div class="board-columns" data-test="board-columns">
    <section v-for="col in columns" :key="col.id" class="board-column" :data-test="`board-column-${col.id}`">
      <header class="board-column__head"><b>{{ col.label }}</b><span class="num">{{ col.count }}</span></header>
      <div v-for="lane in col.lanes" :key="lane.state" class="board-lane" :data-over="over === lane.state || undefined" :data-refused="refusal(lane.state) ? true : undefined"
           :data-test="`board-lane-${lane.state}`" @dragover="allow($event, lane.state)" @dragleave="over = ''" @drop.prevent="drop(lane.state)">
        <div v-if="col.lanes.length > 1 || lane.label !== col.label" class="board-lane__head">
          <span>{{ lane.label }}</span><small v-if="lane.start">naissance</small>
        </div>
        <slot v-if="lane.start" name="start" />
        <p v-if="refusal(lane.state)" class="board-lane__refused" data-test="board-lane-refused">{{ refusal(lane.state) }}</p>
        <BoardCard v-for="p in lane.cards" :key="p.card.id" :placed="p" :state="lane.label" :now="now" :busy="busy" :folded="isFolded(p)"
                   draggable="true" @dragstart="drag($event, p)" @dragend="dragged = null"
                   @move="(card, to) => emit('move', card, to)" @relaunch="(card) => emit('relaunch', card)" @fold="(card) => emit('fold', card)" />
        <p v-if="!lane.cards.length" class="board-lane__empty">—</p>
      </div>
    </section>
  </div>
  <section v-if="strays.length" class="board-strays" data-test="board-strays">
    <h2>Hors du board</h2>
    <p>Ces cartes sont à un état que le board ne déclare pas (ou à aucun) : renvoyez-les vers celui de ses états que vous voulez.</p>
    <BoardCard v-for="p in strays" :key="p.card.id" :placed="p" :state="p.card.state || 'sans état'" stray :now="now" :busy="busy" :folded="isFolded(p)"
               draggable="true" @dragstart="drag($event, p)" @dragend="dragged = null"
               @move="(card, to) => emit('move', card, to)" @relaunch="(card) => emit('relaunch', card)" @fold="(card) => emit('fold', card)" />
  </section>
</template>
