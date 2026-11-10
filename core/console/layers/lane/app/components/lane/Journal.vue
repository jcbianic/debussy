<script setup lang="ts">
// A lane's journal, oldest first: when, who signed it, what happened. It only grows. Presenter: it takes the lines, it draws them.
import type { LaneLine } from "../../utils/lanes";

defineProps<{ journal: LaneLine[] }>();
</script>

<template>
  <section class="lane-section" data-test="lane-journal">
    <h2>Journal</h2>
    <ol v-if="journal.length" class="lane-journal">
      <li v-for="x in journal" :key="x.id" :data-kind="x.kind" data-test="lane-line">
        <time class="num" :datetime="x.at">{{ shortTime(x.at) }}</time>
        <p><b>{{ x.actor_name }}</b> {{ laneLineText(x) }}</p>
      </li>
    </ol>
    <BaseEmpty v-else>Rien n'est encore arrivé à la lane.</BaseEmpty>
  </section>
</template>
