<script setup lang="ts">
// A board's journal, oldest first: when, who signed it, what happened (the board registered, a definition adopted, a message to its
// master, a note). It only grows. Below it, a note to write in it, signed by the Director.
import type { BoardLine } from "../../utils/boards";

defineProps<{ journal: BoardLine[]; busy: boolean; failure: string }>();
const note = defineModel<string>("note", { required: true });
defineEmits<{ note: [] }>();
</script>

<template>
  <section class="board-journal" data-test="board-journal">
    <ol v-if="journal.length" class="board-journal__lines">
      <li v-for="x in journal" :key="x.id" :data-kind="x.kind" data-test="board-line">
        <time class="num" :datetime="x.at">{{ shortTime(x.at) }}</time>
        <p><b>{{ x.actor_name }}</b> {{ boardLineText(x) }}</p>
      </li>
    </ol>
    <BaseEmpty v-else>Rien n'est encore arrivé au board.</BaseEmpty>
    <BaseComposer v-model="note" :busy="busy" :failure="failure" :rows="2" label="Noter au journal" icon="i-lucide-notebook-pen"
                  placeholder="Ce que le journal du board doit garder…" data-test="board-note" @submit="$emit('note')" />
  </section>
</template>
