<script setup lang="ts">
// Le board en colonnes, telles que la brique les donne : chaque colonne porte ses états, chaque état ses cartes, chaque carte les états
// où elle peut aller depuis le sien. Une carte se déplace en la glissant sur un autre état, ou par son menu « déplacer vers ». Ce qu'il
// faut pour entrer, c'est le board qui le juge : son refus revient par la page. Les cartes dont l'état n'est pas du board sont à part.
import type { BoardColumn, BoardPlaced, BoardView } from "../../utils/boards";

const props = defineProps<{ board: BoardView; columns: BoardColumn[]; strays: BoardPlaced[]; busy: boolean }>();
const emit = defineEmits<{ move: [card: number, to: string] }>();
const over = ref("");
const label = (id: string) => boardStateLabel(props.board, id);

function drag(e: DragEvent, p: BoardPlaced) { e.dataTransfer?.setData("text/plain", `${p.card.id}:${p.card.state}`); }
function drop(e: DragEvent, to: string) {
  over.value = "";
  const [id, from] = (e.dataTransfer?.getData("text/plain") ?? "").split(":");
  if (id && from !== to) emit("move", Number(id), to);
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
      <div v-for="lane in col.lanes" :key="lane.state" class="board-lane" :data-over="over === lane.state || undefined" :data-test="`board-lane-${lane.state}`"
           @dragover.prevent="over = lane.state" @dragleave="over = ''" @drop.prevent="drop($event, lane.state)">
        <div v-if="col.lanes.length > 1 || lane.label !== col.label" class="board-lane__head">
          <span>{{ lane.label }}</span><small v-if="lane.start">naissance</small>
        </div>
        <article v-for="p in lane.cards" :key="p.card.id" class="board-card" draggable="true" data-test="board-card" @dragstart="drag($event, p)">
          <NuxtLink :to="boardCardPath(board.id, p.card.id)" class="board-link">{{ p.card.title }}</NuxtLink>
          <div class="board-card__foot">
            <span class="num">n° {{ p.card.id }}</span>
            <select class="board-move" :disabled="busy || !p.targets.length" :aria-label="`Déplacer la carte ${p.card.id}`" data-test="board-move" @change="pick($event, p)">
              <option value="">déplacer vers…</option>
              <option v-for="t in p.targets" :key="t" :value="t">{{ label(t) }}</option>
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
    <article v-for="p in strays" :key="p.card.id" class="board-card" draggable="true" @dragstart="drag($event, p)">
      <NuxtLink :to="boardCardPath(board.id, p.card.id)" class="board-link">{{ p.card.title }}</NuxtLink>
      <div class="board-card__foot">
        <span class="num">{{ p.card.state || "sans état" }}</span>
        <select class="board-move" :disabled="busy || !p.targets.length" :aria-label="`Déplacer la carte ${p.card.id}`" @change="pick($event, p)">
          <option value="">déplacer vers…</option>
          <option v-for="t in p.targets" :key="t" :value="t">{{ label(t) }}</option>
        </select>
      </div>
    </article>
  </section>
</template>
