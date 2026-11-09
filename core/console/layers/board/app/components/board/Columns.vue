<script setup lang="ts">
// The board in columns, as the brick gives them: each column carries its states, each state its cards, each card its moves, judged by its
// board, and what it awaits (the decisions its board names). A card is moved by dragging it onto another state, or through its « déplacer vers » menu; a state the board refuses it is greyed
// out in the menu, and does not take it when it is dragged there: it says why. The lane of the state a card is born in offers the `start` slot, where the page puts its way to create one.
// The cards whose state is not the board's are apart.
import type { BoardColumn, BoardPlaced } from "../../utils/boards";

defineProps<{ columns: BoardColumn[]; strays: BoardPlaced[]; busy: boolean }>();
const emit = defineEmits<{ move: [card: number, to: string] }>();
const over = ref("");
const dragged = ref<BoardPlaced | null>(null);
const refusal = (to: string) => (dragged.value ? boardRefusal(dragged.value, to) : "");

function drag(e: DragEvent, p: BoardPlaced) { dragged.value = p; e.dataTransfer?.setData("text/plain", String(p.card.id)); }
function allow(e: DragEvent, to: string) { if (!refusal(to)) { e.preventDefault(); over.value = to; } }
function drop(to: string) {
  const p = dragged.value;
  over.value = "";
  dragged.value = null;
  if (p && p.card.state !== to && !boardRefusal(p, to)) emit("move", p.card.id, to);
}
function pick(e: Event, p: BoardPlaced) {
  const select = e.target as HTMLSelectElement;
  if (select.value) emit("move", p.card.id, select.value);
  select.value = "";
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
        <article v-for="p in lane.cards" :key="p.card.id" class="board-card" draggable="true" data-test="board-card" @dragstart="drag($event, p)" @dragend="dragged = null">
          <NuxtLink :to="boardCardPath(p.card.board, p.card.id)" class="board-link">{{ p.card.title }}</NuxtLink>
          <p v-if="p.awaited.length" class="board-card__awaits" data-test="board-card-awaits">{{ boardAwaitedText(p) }}</p>
          <div class="board-card__foot">
            <span class="num">n° {{ p.card.id }}</span>
            <select class="board-move" :disabled="busy || !boardCanMove(p)" :aria-label="`Déplacer la carte ${p.card.id}`" data-test="board-move" @change="pick($event, p)">
              <option value="">déplacer vers…</option>
              <option v-for="m in p.moves" :key="m.state" :value="m.state" :disabled="!!m.refused" :title="m.refused || undefined">{{ boardMoveText(m) }}</option>
            </select>
          </div>
        </article>
        <p v-if="!lane.cards.length" class="board-lane__empty">—</p>
      </div>
    </section>
  </div>
  <section v-if="strays.length" class="board-strays" data-test="board-strays">
    <h2>Hors du board</h2>
    <p>Ces cartes sont à un état que le board ne déclare pas (ou à aucun) : renvoyez-les vers celui de ses états que vous voulez.</p>
    <article v-for="p in strays" :key="p.card.id" class="board-card" draggable="true" @dragstart="drag($event, p)" @dragend="dragged = null">
      <NuxtLink :to="boardCardPath(p.card.board, p.card.id)" class="board-link">{{ p.card.title }}</NuxtLink>
      <div class="board-card__foot">
        <span class="num">{{ p.card.state || "sans état" }}</span>
        <select class="board-move" :disabled="busy || !boardCanMove(p)" :aria-label="`Déplacer la carte ${p.card.id}`" @change="pick($event, p)">
          <option value="">déplacer vers…</option>
          <option v-for="m in p.moves" :key="m.state" :value="m.state" :disabled="!!m.refused" :title="m.refused || undefined">{{ boardMoveText(m) }}</option>
        </select>
      </div>
    </article>
  </section>
</template>
