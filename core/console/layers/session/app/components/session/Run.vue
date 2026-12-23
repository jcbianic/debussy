<script setup lang="ts">
// three slots let a page put what it knows of the thread there, never knowing what the run holds
import type { StepRead } from "../../composables/useSessionVerbatim";
import type { ChatRun, Who } from "../../utils/chat";
import type { Persona } from "~/utils/persona";
const { shortTime, usd } = useFormat();

const { t } = useI18n();
const tongue = useTongue();
const { duration } = useFormat();
defineProps<{ run: ChatRun; session: string; now: number; persona?: Persona | null; harness?: string; who?: Who; reads?: Record<string, Pick<StepRead, "state" | "step">> }>();
defineEmits<{ "in-force": []; unfold: [n: number, i: number]; retry: [n: number, i: number] }>();
</script>

<template>
  <section class="chat__run" :data-state="run.live ? 'live' : run.failed ? 'bad' : undefined" :aria-label="t('session.runLabel', { n: run.n })">
    <span class="chat__anchor" :data-run="run.n" />
    <div class="chat__label">
      <b data-test="run-n" :title="t('session.runs.debussy', { version: run.debussy || t('session.runs.debussyUnknown') })">{{ t('session.run', { n: run.n }) }}</b>
      <span>{{ duration(run.start, run.end, now) }}</span>
      <span v-if="run.turns">{{ t('session.runs.turns', { n: run.turns }) }}</span>
      <span v-if="run.cost !== null" data-test="run-cost" :title="costTitle(run.models, usd, tongue) || undefined">{{ usd(run.cost) }}</span>
      <button v-if="run.applied === false" type="button" class="chat__unapplied" data-test="run-unapplied" data-opens="in-force" :title="t('session.inForce.unapplied.title')" @click="$emit('in-force')"><UIcon name="i-lucide-info" class="icon-s" />{{ t('session.inForce.unapplied.mark') }}</button>
      <BasePill v-if="run.live" tone="active">{{ t('session.live') }}</BasePill>
      <BasePill v-else-if="run.failed" tone="bad">{{ t('session.failed') }}</BasePill>
    </div>
    <template v-for="m in run.asked" :key="m.id ?? m.at">
    <div class="chat__said" :data-side="senderSpeaker(m, who, tongue).side" :data-sender="m.sender">
      <BasePersona :voice="senderSpeaker(m, who, tongue).voice" :side="senderSpeaker(m, who, tongue).side">
        <details v-if="m.preamble" class="chat__preamble" data-test="preamble">
          <summary>{{ t('session.runs.brief', { n: m.preamble.split("\n").length }) }}</summary>
          <div class="chat__preamble-text">{{ m.preamble }}</div>
        </details>
        <BaseBubble v-if="m.report" :side="senderSpeaker(m, who, tongue).bubble" data-test="bubble"><SessionReport :report="m.report" :who="reporter(m, who)" /></BaseBubble>
        <BaseBubble v-else-if="m.text || m.files.length" :side="senderSpeaker(m, who, tongue).bubble" :copy="m.text" data-test="bubble">{{ m.text }}<SessionFiles :session="session" :files="m.files" /></BaseBubble>
      </BasePersona>
      <small class="chat__seen"><UIcon name="i-lucide-check-check" class="icon-s chat__tick" />{{ senderSpeaker(m, who, tongue).by }} · {{ shortTime(m.at) }} · {{ t('session.runs.read') }}</small>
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
        <span v-else-if="!run.live" class="chat__none">{{ sessionStatusLabel(run.status, tongue) }}</span>
      </BaseBubble>
    </BasePersona>
    <slot name="beneath" :run="run.n" />
  </section>
</template>
