<script setup lang="ts">
// PROTOTYPE A « Lecture » (throwaway): the messages no run has read yet, after the last run, held by a dashed line (the run to come):
// outlined, not filled, and saying when they will be read (`live`: a run goes, the next one reads them).
import type { MessageView } from "../../../utils/sessions";

defineProps<{ queue: MessageView[]; live: boolean }>();
</script>

<template>
  <section v-if="queue.length" class="pa-run" data-state="next" aria-label="En attente">
    <div class="pa-run__label">
      <b>prochain run</b>
      <span>{{ queue.length }} message{{ queue.length > 1 ? "s" : "" }} en attente</span>
    </div>
    <div v-for="m in queue" :key="m.id ?? m.at" class="pa-ask" data-state="pending" data-test="bubble">
      <div class="pa-ask__body">{{ m.body }}</div>
      <small class="pa-ask__who"><UIcon name="i-lucide-clock" class="icon-s" />{{ m.sender_name }} · {{ shortTime(m.at) }} · pas encore lu{{ live ? ", le sera au prochain run" : "" }}</small>
    </div>
  </section>
</template>
