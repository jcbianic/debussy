<script setup lang="ts">
// One run of the conversation, held by a line on its left, its label stuck at the top (its number, how long, its turns, its cost; going
// or failed, the line takes the tint): what was asked of it on the right, marked read by it; then the agent, what it did on the way
// folded beside its name (SessionWork), and its answer in a bubble, its markdown drawn. Its marker (`data-run`) serves the navigation.
import type { ChatRun } from "../../utils/chat";

defineProps<{ run: ChatRun; session: string; now: number }>();
</script>

<template>
  <section class="chat__run" :data-state="run.live ? 'live' : run.failed ? 'bad' : undefined" :aria-label="`Run ${run.n}`">
    <span class="chat__anchor" :data-run="run.n" />
    <div class="chat__label">
      <b>run {{ run.n }}</b>
      <span>{{ duration(run.start, run.end, now) }}</span>
      <span v-if="run.turns">{{ run.turns }} tour{{ run.turns > 1 ? "s" : "" }}</span>
      <span v-if="run.cost !== null">{{ usd(run.cost) }}</span>
      <BasePill v-if="run.live" tone="active">en cours</BasePill>
      <BasePill v-else-if="run.failed" tone="bad">échec</BasePill>
    </div>
    <div v-for="m in run.asked" :key="m.id ?? m.at" class="chat__said">
      <BaseBubble side="out" data-test="bubble">{{ m.body }}<SessionFiles :session="session" :files="m.files" /></BaseBubble>
      <small class="chat__seen"><UIcon name="i-lucide-check-check" class="icon-s chat__tick" />{{ m.sender_name }} · {{ shortTime(m.at) }} · lu par ce run</small>
    </div>
    <div class="chat__agent">
      <div class="chat__who">
        <span class="chat__mark"><UIcon name="i-lucide-sparkle" class="icon-s" /></span>
        <b>Agent</b>
        <span v-if="run.end">{{ shortTime(run.end) }}</span>
        <SessionWork :steps="run.steps" :live="run.live" />
      </div>
      <BaseBubble side="in" :typing="run.live && !run.result" :tone="run.failed ? 'bad' : undefined" data-test="bubble">
        <BaseMarkdown v-if="run.result" :text="run.result" />
        <span v-else-if="!run.live" class="chat__none">{{ run.status }}</span>
      </BaseBubble>
    </div>
  </section>
</template>
