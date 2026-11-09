<script setup lang="ts">
// PROTOTYPE A « Lecture » (throwaway): the agent's answer is no bubble but a text to read, full measure, its markdown rendered; what
// the run did on the way (its words and its tools, in order) folds into one line above it, unfolded on a click. What was asked stays a
// quiet bubble on the right.
import type { ChatRun } from "../../../utils/chat";

const props = defineProps<{ run: ChatRun; now: number }>();
const steps = computed(() => protoChatSteps(props.run));
const failed = computed(() => statusTone(props.run.status) === "bad");
const open = ref(false);
const latest = computed(() => props.run.says[props.run.says.length - 1] ?? "");
</script>

<template>
  <div class="pa-run">
    <div v-for="m in run.asked" :key="m.id ?? m.at" class="pa-ask">
      <div class="pa-ask__body">{{ m.body }}</div>
      <small class="pa-ask__who">{{ m.sender_name }} · {{ shortTime(m.at) }}</small>
    </div>
    <article class="pa-answer" :data-failed="failed || undefined" data-test="bubble">
      <header class="pa-answer__head">
        <span class="pa-answer__mark"><UIcon name="i-lucide-sparkle" class="icon-s" /></span>
        <b>Agent</b>
        <span>run {{ run.n }}</span>
        <span>{{ shortTime(run.end ?? run.start) }}</span>
        <span>{{ duration(run.start, run.end, now) }}</span>
        <span v-if="run.cost !== null">{{ usd(run.cost) }}</span>
        <BasePill v-if="failed" tone="bad">échec</BasePill>
      </header>
      <button v-if="steps.length" type="button" class="pa-work" :aria-expanded="open" @click="open = !open">
        <UIcon :name="open ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" class="icon-s" />
        <span class="pa-work__label">{{ run.live ? "Travaille…" : "Travail" }}</span>
        <span>{{ protoChatWork(run) }}</span>
        <span v-if="!open" class="pa-work__hint">{{ run.live ? latest : toolSummary(run.tools) }}</span>
      </button>
      <ol v-if="open" class="pa-steps">
        <li v-for="(s, i) in steps" :key="i" :data-kind="s.kind">
          <!-- eslint-disable-next-line vue/no-v-html -- PROTOTYPE: the text is escaped before it is rendered -->
          <div v-if="s.kind === 'say'" class="proto-md" v-html="protoChatMarkdown(s.text)" />
          <template v-else><SessionProtoTool v-for="(t, j) in s.tools" :key="j" :tool="t" /></template>
        </li>
      </ol>
      <!-- eslint-disable-next-line vue/no-v-html -- PROTOTYPE: the text is escaped before it is rendered -->
      <div v-if="run.result" class="proto-md" v-html="protoChatMarkdown(run.result)" />
      <span v-else-if="run.live" class="bubble__typing" role="status" aria-label="En cours"><i /><i /><i /></span>
      <p v-else class="pa-empty">{{ run.status }}</p>
    </article>
  </div>
</template>
