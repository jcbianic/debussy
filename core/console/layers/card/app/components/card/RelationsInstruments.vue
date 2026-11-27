<script setup lang="ts">
// The panel that follows an open ring of the Relations view: the tools a party used and their calls (the run, the argument, a failed call
// marked), with the commands of `Bash` as a filter; or the skills it activated and when. It draws what it is given (`read`: undefined while it is
// being read); the filter and the tool chosen on the graph are the dashboard's.
import type { CardInstrumentKind, CardInstrumentsRead } from "../../utils/cardRelations";

const props = defineProps<{ name: string; kind: CardInstrumentKind; read?: CardInstrumentsRead; command: string | null; tool: string | null; replay?: boolean }>();
const emit = defineEmits<{ command: [name: string | null] }>();

const { t } = useI18n();
const tongue = useTongue();
const { hour } = useFormat();
const title = computed(() => (props.kind === "tools" ? t("card.relations.toolsOf", { name: props.name }) : props.kind === "skills" ? t("card.relations.skillsOf", { name: props.name }) : t("card.relations.mcpOf", { name: props.name })));
const gap = computed(() => cardInstrumentsEmpty(props.read, props.kind, props.name, tongue.value));
const summary = computed(() => cardInstrumentsSummary(props.read, props.kind, tongue.value, props.replay));
const tools = computed(() => (props.read?.tools ?? []).map((t) => ({
  ...t,
  // Open: the one chosen on the graph (a command is Bash's), else all of them when there are few.
  open: props.tool === t.name || (t.name === "Bash" && !!props.command) || (!props.tool && !props.command && (props.read?.tools.length ?? 0) < 3),
  shown: t.name === "Bash" && props.command ? t.calls.filter((c) => c.command === props.command) : t.calls,
})));
// MCP: the servers, each with its tools and their calls; a server never called is grey, a failing one bad.
const ours = computed(() => !props.read?.servers_of_board);   // a steward's servers: their status is the board's
const servers = computed(() => (props.read?.connectors ?? []).map((c) => ({ ...c, tone: ours.value ? (c.failing ? "bad" : c.calls ? undefined : "unused") : undefined, word: !ours.value ? t("card.relations.onBoard") : c.failing ? t("card.relations.failingOne") : c.calls ? "" : t("card.relations.unused"), calls_: c.tools.flatMap((x) => x.calls.map((k) => ({ ...k, tool: x.name }))) })));
const toggle = (name: string) => emit("command", props.command === name ? null : name);
</script>

<template>
  <aside class="card-rel__used" data-test="relations-instruments" :aria-label="title">
    <header class="card-rel__sumhead">
      <b data-test="instruments-head">{{ title }}</b>
      <span>{{ summary }}<template v-if="command"> · {{ t("card.relations.filter", { command }) }}</template></span>
    </header>
    <p v-if="gap" class="card-rel__none" data-test="instruments-empty">{{ gap }}</p>
    <ul v-else-if="kind === 'mcp'" class="card-rel__tools">
      <li v-for="s in servers" :key="s.name">
        <details open data-test="instruments-server" :data-server="s.name" :data-tone="s.tone">
          <summary><b>{{ s.name }}<template v-if="s.word"> · {{ s.word }}</template></b><span>{{ tongue.label("card.relations.calls", { n: s.calls }) }}</span></summary>
          <div v-if="s.tools.length" class="card-rel__cmds" role="group" :aria-label="t('card.relations.serverTools')">
            <span v-for="x in s.tools" :key="x.name" data-test="instruments-mcp-tool" :data-tool="x.name">{{ x.name }} ×{{ x.uses }}</span>
          </div>
          <ol class="card-rel__calls">
            <li v-for="(c, i) in s.calls_" :key="i" :data-failed="!c.ok || undefined" data-test="instruments-call"><span>{{ t("card.relations.run", { n: c.run }) }}</span><code>{{ c.tool }} {{ c.arg }}</code></li>
          </ol>
        </details>
      </li>
    </ul>
    <ul v-else-if="kind === 'tools'" class="card-rel__tools">
      <li v-for="entry in tools" :key="entry.name">
        <details :open="entry.open" data-test="instruments-tool" :data-tool="entry.name">
          <summary><b>{{ entry.name }}</b><span>{{ tongue.label("card.relations.calls", { n: entry.uses }) }}</span></summary>
          <div v-if="entry.commands?.length" class="card-rel__cmds" role="group" :aria-label="t('card.relations.bashByCommand')">
            <button v-for="c in entry.commands" :key="c.name" type="button" :aria-pressed="command === c.name" data-test="instruments-command" :data-command="c.name" @click="toggle(c.name)">{{ c.name }} ×{{ c.uses }}</button>
          </div>
          <ol class="card-rel__calls">
            <li v-for="(c, i) in entry.shown" :key="i" :data-failed="!c.ok || undefined" data-test="instruments-call"><span>{{ t("card.relations.run", { n: c.run }) }}</span><code>{{ c.arg || "—" }}</code></li>
          </ol>
        </details>
      </li>
    </ul>
    <ul v-else class="card-rel__tools">
      <li v-for="s in read?.skills" :key="s.name">
        <details open data-test="instruments-skill">
          <summary><b>{{ s.name }}</b><span>{{ tongue.label("card.relations.activations", { n: s.uses }) }}</span></summary>
          <p class="card-rel__none">{{ t("card.relations.at", { times: s.at.map((x) => hour(x)).join(", ") }) }}</p>
        </details>
      </li>
    </ul>
    <p v-if="read?.board_runs && kind !== 'mcp'" class="card-rel__none" data-test="instruments-board">{{ tongue.label("card.relations.boardRuns", { n: read.board_runs }) }}</p>
  </aside>
</template>
