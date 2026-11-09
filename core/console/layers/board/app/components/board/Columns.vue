<script setup lang="ts">
// The board in columns, as the brick gives them: each column carries its states, each state its cards, each card its moves, judged by its
// board, and what it is doing (its activity, ADR 0023), drawn by BoardCard. A card is moved by dragging it onto another state; a state the board refuses it does not take it, and says why. The state a card is born in offers the `start` slot, where the page puts its way to create one. The cards whose
// state is not the board's are apart. A card is folded to a line when the page says so (`dense`, or one by one), or by default when its state says so (`fold`, the board's).
import type { BoardColumn, BoardPlaced } from "../../utils/boards";

const props = withDefaults(defineProps<{
  columns: BoardColumn[]; strays: BoardPlaced[]; busy: boolean; now?: number; dense?: boolean; folded?: Record<number, boolean>;
}>(), { now: 0, dense: false, folded: () => ({}) });
const emit = defineEmits<{ move: [card: number, to: string]; relaunch: [card: number]; fold: [card: number, to: boolean] }>();
const over = ref("");
const dragged = ref<BoardPlaced | null>(null);
const refusal = (to: string) => (dragged.value ? boardRefusal(dragged.value, to) : "");
const isFolded = (p: BoardPlaced, byState = false) => props.folded[p.card.id] ?? (props.dense || byState);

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
        <BoardCard v-for="p in s.cards" :key="p.card.id" :placed="p" :state="s.label" :now="now" :busy="busy" :folded="isFolded(p, s.fold)"
                   draggable="true" @dragstart="drag($event, p)" @dragend="dragged = null"
                   @relaunch="(card) => emit('relaunch', card)" @fold="(card) => emit('fold', card, !isFolded(p, s.fold))" />
        <p v-if="!s.cards.length" class="board-state__empty">—</p>
      </div>
    </section>
  </div>
  <section v-if="strays.length" class="board-strays" data-test="board-strays">
    <h2>Hors de leur chemin</h2>
    <p>Ces cartes sont à un état que leur type ne traverse pas (ou que le board ne déclare plus), ou leur type n'est plus déclaré : le master du board les replace ; renvoyez-les vers un état de leur chemin, ou changez leur type depuis leur page.</p>
    <BoardCard v-for="p in strays" :key="p.card.id" :placed="p" :state="p.card.state || 'sans état'" stray :now="now" :busy="busy" :folded="isFolded(p)"
               draggable="true" @dragstart="drag($event, p)" @dragend="dragged = null"
               @relaunch="(card) => emit('relaunch', card)" @fold="(card) => emit('fold', card, !isFolded(p))" />
  </section>
</template>
