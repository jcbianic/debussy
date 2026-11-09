<script setup lang="ts">
// PROTOTYPE D « Marge » (throwaway): two columns per run. On the left, the dialogue alone: what was asked (the bubble as it is) and the
// answer, its markdown rendered, unboxed. On the right, in the margin, what the run did on the way, small and in order, stuck to the
// top while the answer scrolls. Narrow, the margin goes under the answer.
import type { ChatRun } from "../../../utils/chat";

const props = defineProps<{ run: ChatRun; now: number }>();
const steps = computed(() => protoChatSteps(props.run));
const failed = computed(() => statusTone(props.run.status) === "bad");
</script>

<template>
  <div class="pd-run">
    <div class="pd-main">
      <BaseBubble v-for="m in run.asked" :key="m.id ?? m.at" side="out" :head="`${m.sender_name} · ${shortTime(m.at)}`">{{ m.body }}</BaseBubble>
      <article class="pd-answer" :data-failed="failed || undefined" data-test="bubble">
        <header class="pd-answer__head">
          <b>Agent</b><span>run {{ run.n }} · {{ shortTime(run.end ?? run.start) }}</span>
          <BasePill v-if="failed" tone="bad">échec</BasePill>
        </header>
        <!-- eslint-disable-next-line vue/no-v-html -- PROTOTYPE: the text is escaped before it is rendered -->
        <div v-if="run.result" class="proto-md" v-html="protoChatMarkdown(run.result)" />
        <span v-else-if="run.live" class="bubble__typing" role="status" aria-label="En cours"><i /><i /><i /></span>
        <p v-else class="pd-empty">{{ run.status }}</p>
      </article>
    </div>
    <aside v-if="steps.length" class="pd-margin" :aria-label="`Déroulé du run ${run.n}`">
      <div class="pd-margin__head">Déroulé</div>
      <div class="pd-margin__facts">{{ duration(run.start, run.end, now) }}<template v-if="run.turns"> · {{ run.turns }} tours</template><template v-if="run.cost !== null"> · {{ usd(run.cost) }}</template></div>
      <ol class="pd-steps">
        <li v-for="(s, i) in steps" :key="i" :data-kind="s.kind">
          <!-- eslint-disable-next-line vue/no-v-html -- PROTOTYPE: the text is escaped before it is rendered -->
          <div v-if="s.kind === 'say'" class="proto-md" v-html="protoChatMarkdown(s.text)" />
          <template v-else><SessionProtoTool v-for="(t, j) in s.tools" :key="j" :tool="t" /></template>
        </li>
      </ol>
    </aside>
  </div>
</template>
