<script setup lang="ts">
// The board in columns, as the brick gives them: each column carries its states, each state its cards, each card its moves, judged by its
// board. A card is moved by dragging it onto another state, or through its « déplacer vers » menu; a state the board refuses it is greyed
// out in the menu, and does not take it when it is dragged there: it says why. Each card says its type. The cards off their type's path
// (or whose type the board no longer declares) are apart.
import type { BoardColumn, BoardPlaced, BoardType } from "../../utils/boards";

defineProps<{ columns: BoardColumn[]; strays: BoardPlaced[]; types: BoardType[]; busy: boolean }>();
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
        <p v-if="refusal(lane.state)" class="board-lane__refused" data-test="board-lane-refused">{{ refusal(lane.state) }}</p>
        <article v-for="p in lane.cards" :key="p.card.id" class="board-card" draggable="true" data-test="board-card" @dragstart="drag($event, p)" @dragend="dragged = null">
          <NuxtLink :to="boardCardPath(p.card.board, p.card.id)" class="board-link">{{ p.card.title }}</NuxtLink>
          <div class="board-card__foot">
            <span class="num">n° {{ p.card.id }} · <span data-test="board-card-type">{{ boardTypeLabel(types, p.card.type) }}</span></span>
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
    <h2>Hors de leur chemin</h2>
    <p>Ces cartes sont à un état que leur type ne traverse pas (ou que le board ne déclare plus), ou leur type n'est plus déclaré : renvoyez-les à la naissance de leur type, ou donnez-leur un type depuis leur page.</p>
    <article v-for="p in strays" :key="p.card.id" class="board-card" draggable="true" data-test="board-stray" @dragstart="drag($event, p)" @dragend="dragged = null">
      <NuxtLink :to="boardCardPath(p.card.board, p.card.id)" class="board-link">{{ p.card.title }}</NuxtLink>
      <div class="board-card__foot">
        <span class="num">{{ p.card.state || "sans état" }} · {{ boardTypeLabel(types, p.card.type) || "sans type" }}</span>
        <select class="board-move" :disabled="busy || !boardCanMove(p)" :aria-label="`Déplacer la carte ${p.card.id}`" @change="pick($event, p)">
          <option value="">déplacer vers…</option>
          <option v-for="m in p.moves" :key="m.state" :value="m.state" :disabled="!!m.refused" :title="m.refused || undefined">{{ boardMoveText(m) }}</option>
        </select>
      </div>
    </article>
  </section>
</template>
