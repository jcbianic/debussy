<script setup lang="ts">
// The board in columns, as the brick gives them: each column carries its states, each state its cards, each card its moves, judged by its
// board, and what it is doing (its activity, ADR 0023), drawn by BoardCard. A card is moved by dragging it onto another state, or through
// its « déplacer vers » menu; a state the board refuses it is greyed out in the menu, and does not take it when it is dragged there: it
// says why. The state a card is born in offers the `start` slot, where the page puts its way to create one. The cards whose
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
      <div v-for="s in col.states" :key="s.state" class="board-state" :data-over="over === s.state || undefined" :data-refused="refusal(s.state) ? true : undefined"
           :data-test="`board-state-${s.state}`" @dragover="allow($event, s.state)" @dragleave="over = ''" @drop.prevent="drop(s.state)">
        <div v-if="col.states.length > 1 || s.label !== col.label" class="board-state__head">
          <span>{{ s.label }}</span><small v-if="s.start">naissance</small>
        </div>
        <slot v-if="s.start" name="start" />
        <p v-if="refusal(s.state)" class="board-state__refused" data-test="board-state-refused">{{ refusal(s.state) }}</p>
        <BoardCard v-for="p in s.cards" :key="p.card.id" :placed="p" :state="s.label" :now="now" :busy="busy" :folded="isFolded(p)"
                   draggable="true" @dragstart="drag($event, p)" @dragend="dragged = null"
                   @move="(card, to) => emit('move', card, to)" @relaunch="(card) => emit('relaunch', card)" @fold="(card) => emit('fold', card)" />
        <p v-if="!s.cards.length" class="board-state__empty">—</p>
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
