<script setup lang="ts">
// One run of the conversation, held by a line on its left, its label stuck at the top (its number, how long, its turns, its cost; going
// or failed, the line takes the tint): what was asked of it (what its start put before the text, the instructions, folded above the bubble, on its edge), each message by whoever sent it (BasePersona: the Director's to the right,
// an agent's or the engine's to the left, in a bubble of its own), marked read by it; then the agent, what it did on the way
// folded beside its name (SessionWork), and its answer in a bubble, its markdown drawn: the agent is its persona (BasePersona). Its marker (`data-run`) serves the navigation.
import type { ChatRun, Who } from "../../utils/chat";
import type { Persona } from "~/utils/persona";
const { shortTime } = useFormat();

defineProps<{ run: ChatRun; session: string; now: number; persona?: Persona | null; who?: Who }>();
</script>

<template>
  <section class="chat__run" :data-state="run.live ? 'live' : run.failed ? 'bad' : undefined" :aria-label="`Run ${run.n}`">
    <span class="chat__anchor" :data-run="run.n" />
    <div class="chat__label">
      <b>run {{ run.n }}</b>
      <span>{{ duration(run.start, run.end, now) }}</span>
      <span v-if="run.turns">{{ run.turns }} tour{{ run.turns > 1 ? "s" : "" }}</span>
      <span v-if="run.cost !== null">{{ usd(run.cost) }}</span>
      <span v-for="m in run.models" :key="m.model" data-test="run-model" :title="m.estimated ? 'modèle demandé : le run n\'a pas dit lequel l\'a servi' : m.model">{{ m.estimated ? "~" : "" }}{{ m.family }} {{ usd(m.cost_usd) }}</span>
      <span data-test="run-debussy" title="le Debussy qui a lancé ce run">{{ run.debussy || "inconnu" }}</span>
      <BasePill v-if="run.live" tone="active">en cours</BasePill>
      <BasePill v-else-if="run.failed" tone="bad">échec</BasePill>
    </div>
    <div v-for="m in run.asked" :key="m.id ?? m.at" class="chat__said" :data-side="senderSpeaker(m, who).side" :data-sender="m.sender">
      <BasePersona :voice="senderSpeaker(m, who).voice" :side="senderSpeaker(m, who).side">
        <details v-if="m.preamble" class="chat__preamble" data-test="preamble">
          <summary>Instructions système · {{ m.preamble.split("\n").length }} lignes</summary>
          <div class="chat__preamble-text">{{ m.preamble }}</div>
        </details>
        <BaseBubble :side="senderSpeaker(m, who).bubble" :copy="m.text" data-test="bubble">{{ m.text }}<SessionFiles :session="session" :files="m.files" /></BaseBubble>
      </BasePersona>
      <small class="chat__seen"><UIcon name="i-lucide-check-check" class="icon-s chat__tick" />{{ m.sender_name }} · {{ shortTime(m.at) }} · lu par ce run</small>
    </div>
    <BasePersona class="chat__agent" :persona="persona ?? null">
      <template #meta>
        <span v-if="run.end">{{ shortTime(run.end) }}</span>
        <SessionWork :steps="run.steps" :live="run.live" />
      </template>
      <BaseBubble side="in" :typing="run.live && !run.result" :tone="run.failed ? 'bad' : undefined" :copy="run.result || undefined" data-test="bubble">
        <BaseMarkdown v-if="run.result" :text="run.result" />
        <span v-else-if="!run.live" class="chat__none">{{ run.status }}</span>
      </BaseBubble>
    </BasePersona>
  </section>
</template>
