<script setup lang="ts">
// PROTOTYPE B « Fiche » (throwaway): a run is one sheet, question and answer together: its head (status, time, turns, cost), what was
// asked of it quoted, then three tabs: the answer (its markdown rendered, shown first), the course of the run (its words in order, the
// tools under them), its tools as a table. One thing read at a time.
import type { ChatRun } from "../../../utils/chat";

const props = defineProps<{ run: ChatRun; now: number }>();
const LABELS: Record<string, string> = { starting: "démarre", running: "en cours", done: "terminé", failed: "échec", stopped: "arrêté", lost: "perdu" };
const steps = computed(() => protoChatSteps(props.run));
const tone = computed(() => statusTone(props.run.status));
const failedTools = computed(() => props.run.tools.filter((t) => !t.ok).length);
const tab = ref<"answer" | "steps" | "tools">(props.run.result || !props.run.live ? "answer" : "steps");
const row = ref<number | null>(null);
</script>

<template>
  <article class="pf-sheet" :data-tone="tone" data-test="bubble">
    <header class="pf-sheet__head">
      <b>Run {{ run.n }}</b>
      <BasePill :tone="tone">{{ LABELS[run.status] ?? run.status }}</BasePill>
      <span class="pf-sheet__facts">{{ shortTime(run.start) }} · {{ duration(run.start, run.end, now) }}<template v-if="run.turns"> · {{ run.turns }} tours</template><template v-if="run.cost !== null"> · {{ usd(run.cost) }}</template></span>
    </header>
    <blockquote v-for="m in run.asked" :key="m.id ?? m.at" class="pf-ask">
      <p>{{ m.body }}</p>
      <footer>{{ m.sender_name }} · {{ shortTime(m.at) }}</footer>
    </blockquote>
    <div class="pf-tabs" role="tablist">
      <button type="button" role="tab" :aria-selected="tab === 'answer'" @click="tab = 'answer'">Réponse</button>
      <button type="button" role="tab" :aria-selected="tab === 'steps'" :disabled="!steps.length" @click="tab = 'steps'">Déroulé <span class="pf-tabs__n">{{ run.says.length }}</span></button>
      <button type="button" role="tab" :aria-selected="tab === 'tools'" :disabled="!run.tools.length" @click="tab = 'tools'">
        Outils <span class="pf-tabs__n">{{ run.tools.length }}</span><span v-if="failedTools" class="pf-tabs__bad">{{ failedTools }} échec{{ failedTools > 1 ? "s" : "" }}</span>
      </button>
    </div>
    <div class="pf-body">
      <template v-if="tab === 'answer'">
        <!-- eslint-disable-next-line vue/no-v-html -- PROTOTYPE: the text is escaped before it is rendered -->
        <div v-if="run.result" class="proto-md" v-html="protoChatMarkdown(run.result)" />
        <span v-else-if="run.live" class="bubble__typing" role="status" aria-label="En cours"><i /><i /><i /></span>
        <p v-else class="pf-empty">Pas de réponse : {{ run.status }}</p>
      </template>
      <ol v-else-if="tab === 'steps'" class="pf-steps">
        <li v-for="(s, i) in steps" :key="i" :data-kind="s.kind">
          <!-- eslint-disable-next-line vue/no-v-html -- PROTOTYPE: the text is escaped before it is rendered -->
          <div v-if="s.kind === 'say'" class="proto-md" v-html="protoChatMarkdown(s.text)" />
          <span v-else class="pf-chips">
            <span v-for="(t, j) in s.tools" :key="j" class="pf-chip" :data-failed="!t.ok || undefined"><UIcon :name="toolIcon(t.name)" class="icon-s" />{{ protoChatTool(t.name) }}</span>
          </span>
        </li>
      </ol>
      <table v-else class="pf-tooltable">
        <tbody>
          <template v-for="(t, i) in run.tools" :key="i">
            <tr :data-failed="!t.ok || undefined" :aria-expanded="row === i" @click="row = row === i ? null : i">
              <td class="pf-tooltable__name"><UIcon :name="toolIcon(t.name)" class="icon-s" />{{ protoChatTool(t.name) }}</td>
              <td class="pf-tooltable__arg">{{ protoChatArg(t) }}</td>
              <td class="pf-tooltable__ok">{{ t.ok ? "✓" : "échec" }}</td>
            </tr>
            <tr v-if="row === i" class="pf-tooltable__more">
              <td colspan="3">
                <pre class="tool-arg mono">{{ t.arg || "—" }}</pre>
                <pre v-if="t.output" class="tool-arg tool-output mono">{{ t.output }}</pre>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
  </article>
</template>
