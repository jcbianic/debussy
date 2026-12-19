<script setup lang="ts">
// One run of the conversation, held by a line on its left, its label stuck at the top (its number, how long, its turns, its cost; going
// or failed, the line takes the tint): what was asked of it (what its start put before the text, the brief, folded above the bubble, on its edge), each message by whoever sent it (BasePersona: the Director's to the right,
// an agent's or the engine's to the left, in a bubble of its own), marked read by it; then the agent, what it did on the way
// folded beside its name (SessionWork), and its answer in a bubble, its markdown drawn: the agent is its persona (BasePersona). Its marker (`data-run`) serves the navigation. Three slots let a page put what it knows of the thread there, never knowing what the run holds: `beneath` under each message that has a place (`run`, `message`) and under the answer (`run` alone), `during` between the messages and the answer (`run`).
import type { StepRead } from "../../composables/useSessionVerbatim";
import type { ChatRun, Who } from "../../utils/chat";
import type { Persona } from "~/utils/persona";
const { shortTime } = useFormat();

const { t } = useI18n();
const { duration } = useFormat();
defineProps<{ run: ChatRun; session: string; now: number; persona?: Persona | null; harness?: string; who?: Who; reads?: Record<string, Pick<StepRead, "state" | "step">> }>();
defineEmits<{ "in-force": []; unfold: [n: number, i: number]; retry: [n: number, i: number] }>();
</script>

<template>
  <section class="chat__run" :data-state="run.live ? 'live' : run.failed ? 'bad' : undefined" :aria-label="t('session.runLabel', { n: run.n })">
    <span class="chat__anchor" :data-run="run.n" />
    <div class="chat__label">
      <b>{{ t('session.run', { n: run.n }) }}</b>
      <span>{{ duration(run.start, run.end, now) }}</span>
      <span v-if="run.turns">{{ t('session.runs.turns', { n: run.turns }) }}</span>
      <span v-if="run.cost !== null">{{ usd(run.cost) }}</span>
      <span v-for="m in run.models" :key="m.model" data-test="run-model" :title="m.estimated ? t('session.runs.modelAsked') : m.model">{{ m.estimated ? "~" : "" }}{{ m.family }} {{ usd(m.cost_usd) }}</span>
      <span data-test="run-debussy" :title="t('session.runs.debussyTitle')">{{ run.debussy || t('session.runs.debussyUnknown') }}</span>
      <button v-if="run.applied === false" type="button" class="chat__unapplied" data-test="run-unapplied" data-opens="in-force" :title="t('session.inForce.unapplied.title')" @click="$emit('in-force')"><UIcon name="i-lucide-info" class="icon-s" />{{ t('session.inForce.unapplied.mark') }}</button>
      <BasePill v-if="run.live" tone="active">{{ t('session.live') }}</BasePill>
      <BasePill v-else-if="run.failed" tone="bad">{{ t('session.failed') }}</BasePill>
    </div>
    <template v-for="m in run.asked" :key="m.id ?? m.at">
    <div class="chat__said" :data-side="senderSpeaker(m, who).side" :data-sender="m.sender">
      <BasePersona :voice="senderSpeaker(m, who).voice" :side="senderSpeaker(m, who).side">
        <details v-if="m.preamble" class="chat__preamble" data-test="preamble">
          <summary>{{ t('session.runs.brief', { n: m.preamble.split("\n").length }) }}</summary>
          <div class="chat__preamble-text">{{ m.preamble }}</div>
        </details>
        <BaseBubble v-if="m.text || m.files.length" :side="senderSpeaker(m, who).bubble" :copy="m.text" data-test="bubble">{{ m.text }}<SessionFiles :session="session" :files="m.files" /></BaseBubble>
      </BasePersona>
      <small class="chat__seen"><UIcon name="i-lucide-check-check" class="icon-s chat__tick" />{{ m.sender_name }} · {{ shortTime(m.at) }} · {{ t('session.runs.read') }}</small>
    </div>
    <slot v-if="m.id != null" name="beneath" :run="run.n" :message="m.id" />
    </template>
    <slot name="during" :run="run.n" />
    <BasePersona class="chat__agent" :voice="agentVoice(persona, harness)">
      <template #meta>
        <span v-if="run.end">{{ shortTime(run.end) }}</span>
        <SessionWork :steps="run.steps" :live="run.live" :n="run.n" :reads="reads" @unfold="(n, i) => $emit('unfold', n, i)" @retry="(n, i) => $emit('retry', n, i)" />
      </template>
      <BaseBubble side="in" :typing="run.live && !run.result" :tone="run.failed ? 'bad' : undefined" :copy="run.result || undefined" data-test="bubble">
        <BaseMarkdown v-if="run.result" :text="run.result" />
        <span v-else-if="!run.live" class="chat__none">{{ run.status }}</span>
      </BaseBubble>
    </BasePersona>
    <slot name="beneath" :run="run.n" />
  </section>
</template>
