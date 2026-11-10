<script setup lang="ts">
// The messages no run has read yet, after the last run, under a dashed line (the run to come): outlined, each saying the next run will
// read it. Nothing when none waits.
import type { MessageView } from "../../utils/sessions";

defineProps<{ queue: MessageView[]; session: string }>();
</script>

<template>
  <section v-if="queue.length" class="chat__run" data-state="next" aria-label="En attente">
    <div class="chat__label">
      <b>prochain run</b>
      <span>{{ queue.length }} message{{ queue.length > 1 ? "s" : "" }} en attente</span>
    </div>
    <div v-for="m in queue" :key="m.id ?? m.at" class="chat__said" data-state="waiting">
      <BaseBubble side="out" wait data-test="bubble">{{ m.body }}<SessionFiles :session="session" :files="m.files" /></BaseBubble>
      <small class="chat__seen"><UIcon name="i-lucide-clock" class="icon-s" />{{ m.sender_name }} · {{ shortTime(m.at) }} · pas encore lu, le prochain run le lira</small>
    </div>
  </section>
</template>
