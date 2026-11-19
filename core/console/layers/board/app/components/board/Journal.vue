<script setup lang="ts">
// A board's journal, oldest first: when, who signed it, what happened (the board registered, a definition adopted, a message to its
// master, a note of its master). It only grows; the Director writes nothing in it himself: his lines are what his acts leave (ADR 0065).
import type { BoardLine } from "../../utils/boards";

defineProps<{ journal: BoardLine[] }>();
</script>

<template>
  <section class="board-journal" data-test="board-journal">
    <ol v-if="journal.length" class="board-journal__lines">
      <li v-for="x in journal" :key="x.id" :data-kind="x.kind" data-test="board-line">
        <time class="num" :datetime="x.at">{{ shortTime(x.at) }}</time>
        <p><b>{{ x.actor_name }}</b> {{ journalLineText({ ...x, owner: "board:" }) }}</p>
      </li>
    </ol>
    <BaseEmpty v-else>Rien n'est encore arrivé au board.</BaseEmpty>
  </section>
</template>
