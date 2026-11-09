<script setup lang="ts">
// PROTOTYPE C « Journal » (throwaway): a run is a log read top to bottom on a rail: who asked, then each thing the agent said as a step
// of its own (plain text, no longer grey italics), the tools it called under it, and its answer at the end, set apart in a frame
// of its own. The course first, the conclusion last.
import type { ChatRun } from "../../../utils/chat";

const props = defineProps<{ run: ChatRun; now: number }>();
const steps = computed(() => protoChatSteps(props.run));
const failed = computed(() => statusTone(props.run.status) === "bad");
</script>

<template>
  <div class="chat__sep"><span>run {{ run.n }} · {{ duration(run.start, run.end, now) }}<template v-if="run.turns"> · {{ run.turns }} tour{{ run.turns > 1 ? "s" : "" }}</template></span></div>
  <ol class="pc-log" data-test="bubble">
    <li v-for="m in run.asked" :key="m.id ?? m.at" class="pc-node" data-kind="ask">
      <span class="pc-node__dot"><UIcon name="i-lucide-user" class="icon-s" /></span>
      <div>
        <div class="pc-head"><b>{{ m.sender_name }}</b><span>{{ shortTime(m.at) }}</span></div>
        <p class="pc-ask">{{ m.body }}</p>
      </div>
    </li>
    <li v-for="(s, i) in steps" :key="i" class="pc-node" :data-kind="s.kind">
      <span class="pc-node__dot" />
      <!-- eslint-disable-next-line vue/no-v-html -- PROTOTYPE: the text is escaped before it is rendered -->
      <div v-if="s.kind === 'say'" class="proto-md pc-say" v-html="protoChatMarkdown(s.text)" />
      <div v-else class="pc-tools"><SessionProtoTool v-for="(t, j) in s.tools" :key="j" :tool="t" /></div>
    </li>
    <li class="pc-node" data-kind="answer" :data-failed="failed || undefined">
      <span class="pc-node__dot"><UIcon :name="failed ? 'i-lucide-x' : 'i-lucide-sparkle'" class="icon-s" /></span>
      <div>
        <div class="pc-head">
          <b>{{ run.live ? "En cours" : failed ? "Échec" : "Réponse" }}</b>
          <span>{{ shortTime(run.end ?? run.start) }}</span>
          <span v-if="run.cost !== null">{{ usd(run.cost) }}</span>
        </div>
        <div v-if="run.result" class="pc-answer">
          <!-- eslint-disable-next-line vue/no-v-html -- PROTOTYPE: the text is escaped before it is rendered -->
          <div class="proto-md" v-html="protoChatMarkdown(run.result)" />
        </div>
        <span v-else-if="run.live" class="bubble__typing" role="status" aria-label="En cours"><i /><i /><i /></span>
        <p v-else class="pc-say">{{ run.status }}</p>
      </div>
    </li>
  </ol>
</template>
