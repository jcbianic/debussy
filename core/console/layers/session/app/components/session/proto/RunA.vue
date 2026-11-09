<script setup lang="ts">
// PROTOTYPE A « Lecture » (throwaway), second round: a run is a stretch of the thread held by a vertical line on its left, its label at
// the top (stuck while the run scrolls), its tint the run's state (going, failed). In it, what was asked (on the right, marked read by
// this run), then the agent: its name, what it did on the way folded into one line beside it, and its answer in a bubble, the
// markdown rendered at a reading measure.
import type { ChatRun } from "../../../utils/chat";

const props = defineProps<{ run: ChatRun; now: number }>();
const steps = computed(() => protoChatSteps(props.run));
const failed = computed(() => statusTone(props.run.status) === "bad");
const open = ref(false);
const latest = computed(() => props.run.says[props.run.says.length - 1] ?? "");
</script>

<template>
  <section class="pa-run" :data-state="run.live ? 'live' : failed ? 'bad' : undefined" :aria-label="`Run ${run.n}`">
    <div class="pa-run__label">
      <b>run {{ run.n }}</b>
      <span>{{ duration(run.start, run.end, now) }}</span>
      <span v-if="run.turns">{{ run.turns }} tour{{ run.turns > 1 ? "s" : "" }}</span>
      <span v-if="run.cost !== null">{{ usd(run.cost) }}</span>
      <BasePill v-if="run.live" tone="active">en cours</BasePill>
      <BasePill v-else-if="failed" tone="bad">échec</BasePill>
    </div>
    <div v-for="m in run.asked" :key="m.id ?? m.at" class="pa-ask" data-state="read">
      <div class="pa-ask__body">{{ m.body }}</div>
      <small class="pa-ask__who"><UIcon name="i-lucide-check-check" class="icon-s" />{{ m.sender_name }} · {{ shortTime(m.at) }} · lu par ce run</small>
    </div>
    <div class="pa-agent">
      <div class="pa-agent__head">
        <span class="pa-agent__mark"><UIcon name="i-lucide-sparkle" class="icon-s" /></span>
        <b>Agent</b>
        <span v-if="run.end">{{ shortTime(run.end) }}</span>
        <button v-if="steps.length" type="button" class="pa-work" :aria-expanded="open" @click="open = !open">
          <UIcon :name="open ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" class="icon-s" />
          <span class="pa-work__label">{{ run.live ? "Travaille…" : "Travail" }}</span>
          <span>{{ protoChatWork(run) }}</span>
          <span v-if="!open" class="pa-work__hint">{{ run.live ? latest : toolSummary(run.tools) }}</span>
        </button>
      </div>
      <ol v-if="open" class="pa-steps">
        <li v-for="(s, i) in steps" :key="i" :data-kind="s.kind">
          <!-- eslint-disable-next-line vue/no-v-html -- PROTOTYPE: the text is escaped before it is rendered -->
          <div v-if="s.kind === 'say'" class="proto-md" v-html="protoChatMarkdown(s.text)" />
          <template v-else><SessionProtoTool v-for="(t, j) in s.tools" :key="j" :tool="t" /></template>
        </li>
      </ol>
      <div class="pa-bubble" :data-failed="failed || undefined" data-test="bubble">
        <!-- eslint-disable-next-line vue/no-v-html -- PROTOTYPE: the text is escaped before it is rendered -->
        <div v-if="run.result" class="proto-md" v-html="protoChatMarkdown(run.result)" />
        <span v-else-if="run.live" class="bubble__typing" role="status" aria-label="En cours"><i /><i /><i /></span>
        <p v-else class="pa-empty">{{ run.status }}</p>
      </div>
    </div>
  </section>
</template>
