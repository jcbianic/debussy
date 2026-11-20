<script setup lang="ts">
// The panel that follows an open ring of the Relations view: the tools a party used and their calls (the run, the argument, a failed call
// marked), with the commands of `Bash` as a filter; or the skills it activated and when. It draws what it is given (`read`: undefined while it is
// being read); the filter and the tool chosen on the graph are the dashboard's.
import type { CardInstrumentKind, CardInstrumentsRead } from "../../utils/cardRelations";

const props = defineProps<{ name: string; kind: CardInstrumentKind; read?: CardInstrumentsRead; command: string | null; tool: string | null }>();
const emit = defineEmits<{ command: [name: string | null] }>();

const { hour } = useFormat();
const title = computed(() => `${props.kind === "tools" ? "Outils" : "Skills"} de ${props.name}`);
const gap = computed(() => cardInstrumentsEmpty(props.read, props.kind, props.name));
const summary = computed(() => cardInstrumentsSummary(props.read, props.kind));
const tools = computed(() => (props.read?.tools ?? []).map((t) => ({
  ...t,
  // Open: the one chosen on the graph (a command is Bash's), else all of them when there are few.
  open: props.tool === t.name || (t.name === "Bash" && !!props.command) || (!props.tool && !props.command && (props.read?.tools.length ?? 0) < 3),
  shown: t.name === "Bash" && props.command ? t.calls.filter((c) => c.command === props.command) : t.calls,
})));
const toggle = (name: string) => emit("command", props.command === name ? null : name);
</script>

<template>
  <aside class="card-rel__used" data-test="relations-instruments" :aria-label="title">
    <header class="card-rel__sumhead">
      <b data-test="instruments-head">{{ title }}</b>
      <span>{{ summary }}<template v-if="command"> · filtre : {{ command }}</template></span>
    </header>
    <p v-if="gap" class="card-rel__none" data-test="instruments-empty">{{ gap }}</p>
    <ul v-else-if="kind === 'tools'" class="card-rel__tools">
      <li v-for="t in tools" :key="t.name">
        <details :open="t.open" data-test="instruments-tool" :data-tool="t.name">
          <summary><b>{{ t.name }}</b><span>{{ t.uses }} appel{{ t.uses > 1 ? "s" : "" }}</span></summary>
          <div v-if="t.commands?.length" class="card-rel__cmds" role="group" aria-label="Bash par commande">
            <button v-for="c in t.commands" :key="c.name" type="button" :aria-pressed="command === c.name" data-test="instruments-command" :data-command="c.name" @click="toggle(c.name)">{{ c.name }} ×{{ c.uses }}</button>
          </div>
          <ol class="card-rel__calls">
            <li v-for="(c, i) in t.shown" :key="i" :data-failed="!c.ok || undefined" data-test="instruments-call"><span>run {{ c.run }}</span><code>{{ c.arg || "—" }}</code></li>
          </ol>
        </details>
      </li>
    </ul>
    <ul v-else class="card-rel__tools">
      <li v-for="s in read?.skills" :key="s.name">
        <details open data-test="instruments-skill">
          <summary><b>{{ s.name }}</b><span>{{ s.uses }} activation{{ s.uses > 1 ? "s" : "" }}</span></summary>
          <p class="card-rel__none">à {{ s.at.map((t) => hour(t)).join(", ") }}</p>
        </details>
      </li>
    </ul>
  </aside>
</template>
