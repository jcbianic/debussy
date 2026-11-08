<script setup lang="ts">
// Le board en colonnes : chaque colonne porte ses états, chaque état ses cartes. Une carte se déplace en la glissant sur un autre état, ou
// par son menu « déplacer vers », qui ne propose que les états où elle peut aller depuis le sien (`from`). Ce qu'il faut pour entrer (`when`),
// c'est le board qui le juge : son refus revient par la page. Les cartes dont l'état n'est pas du board sont à part, en dessous.
import type { BoardCard, BoardLaneColumn, BoardView } from "../../utils/boards";

const props = defineProps<{ board: BoardView; columns: BoardLaneColumn[]; strays: BoardCard[]; busy: boolean }>();
const emit = defineEmits<{ move: [card: number, to: string] }>();
const over = ref("");
const label = (id: string) => props.board.states.find((s) => s.id === id)?.label ?? id;

function drag(e: DragEvent, card: BoardCard) { e.dataTransfer?.setData("text/plain", `${card.id}:${card.state}`); }
function drop(e: DragEvent, to: string) {
  over.value = "";
  const [id, from] = (e.dataTransfer?.getData("text/plain") ?? "").split(":");
  if (id && from !== to) emit("move", Number(id), to);
}
function pick(e: Event, card: BoardCard) {
  const select = e.target as HTMLSelectElement;
  if (select.value) emit("move", card.id, select.value);
  select.value = "";
}
</script>

<template>
  <div class="board-columns" data-test="board-columns">
    <section v-for="col in columns" :key="col.id" class="board-column" :data-test="`board-column-${col.id}`">
      <header class="board-column__head"><b>{{ col.label }}</b><span class="num">{{ col.count }}</span></header>
      <div v-for="lane in col.lanes" :key="lane.id" class="board-lane" :data-over="over === lane.id || undefined" :data-test="`board-lane-${lane.id}`"
           @dragover.prevent="over = lane.id" @dragleave="over = ''" @drop.prevent="drop($event, lane.id)">
        <div v-if="col.lanes.length > 1 || lane.label !== col.label" class="board-lane__head">
          <span>{{ lane.label }}</span><small v-if="lane.start">naissance</small>
        </div>
        <article v-for="c in lane.cards" :key="c.id" class="board-card" draggable="true" data-test="board-card" @dragstart="drag($event, c)">
          <NuxtLink :to="`/cards/${c.id}`" class="board-link">{{ c.title }}</NuxtLink>
          <div class="board-card__foot">
            <span class="num">n° {{ c.id }}</span>
            <select class="board-move" :disabled="busy || !boardTargets(board, c.state).length" :aria-label="`Déplacer la carte ${c.id}`" data-test="board-move" @change="pick($event, c)">
              <option value="">déplacer vers…</option>
              <option v-for="s in boardTargets(board, c.state)" :key="s.id" :value="s.id">{{ s.label }}</option>
            </select>
          </div>
        </article>
        <p v-if="!lane.cards.length" class="board-lane__empty">—</p>
      </div>
    </section>
  </div>
  <section v-if="strays.length" class="board-strays" data-test="board-strays">
    <h2>Hors du board</h2>
    <p>Ces cartes sont à un état que le board ne déclare pas (ou à aucun) : déplacez-les vers un de ses états.</p>
    <article v-for="c in strays" :key="c.id" class="board-card" draggable="true" @dragstart="drag($event, c)">
      <NuxtLink :to="`/cards/${c.id}`" class="board-link">{{ c.title }}</NuxtLink>
      <div class="board-card__foot">
        <span class="num">{{ c.state || "sans état" }}</span>
        <select class="board-move" :disabled="busy" :aria-label="`Déplacer la carte ${c.id}`" @change="pick($event, c)">
          <option value="">déplacer vers…</option>
          <option v-for="s in boardTargets(board, c.state)" :key="s.id" :value="s.id">{{ label(s.id) }}</option>
        </select>
      </div>
    </article>
  </section>
</template>
