<script setup lang="ts">
// A board's workflow, drawn: a box per state, a curve per `from`, the card types to light one path. What it draws is what the Board brick
// read in the draft (`flow`); a draft that does not read leaves the last drawing and says why (`problem`). Clicking a box or a link
// selects it (`select`, a state id or `source>target`); clicking it again lets it go. A board that groups its states in columns is drawn
// a zone per column, unfolded unless the page lists it in `folded`; its button asks the page to fold it (`fold`, a column id), and a
// folded zone names the state `at` (a card's), if it holds it. Presenter: the page holds what is selected and what is folded.
import type { BoardFlow } from "../../utils/boards";

const props = withDefaults(defineProps<{ flow: BoardFlow | null; problem: string; selected: string; folded?: readonly string[]; at?: string }>(), { folded: () => [], at: "" });
const type = defineModel<string>("type", { required: true });
const emit = defineEmits<{ select: [key: string]; fold: [stage: string] }>();
const layout = computed(() => (props.flow ? flowLayout(props.flow, type.value, props.folded, props.at) : null));
const types = computed(() => [{ id: "", label: "Tout le board" }, ...(props.flow?.types ?? []).map((t) => ({ id: t.id, label: t.label }))]);
const pick = (key: string) => emit("select", props.selected === key ? "" : key);
</script>

<template>
  <section class="board-flow" data-test="board-flow">
    <BaseNotice v-if="problem" tone="bad" icon="i-lucide-circle-alert" data-test="board-flow-problem">Le brouillon ne se lit pas, le dessin est celui d'avant : {{ problem }}</BaseNotice>
    <BaseSegmented v-if="flow && flow.types.length" v-model="type" :options="types" label="Chemin d'un type de carte" data-test="board-flow-type" />
    <p v-if="!layout" class="board-none" data-test="board-flow-none">Rien à dessiner : le brouillon ne se lit pas encore.</p>
    <svg v-else class="board-flow__svg" :viewBox="`0 0 ${layout.width} ${layout.height}`" :width="layout.width" :height="layout.height" role="group" aria-label="Le workflow du board">
      <defs>
        <marker id="board-flow-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L8,4 L0,8 z" class="board-flow__head" /></marker>
      </defs>
      <g v-for="z in layout.zones" :key="z.stage.id" class="board-flow__zone" :data-folded="z.folded || undefined" :data-lit="z.lit || undefined" :data-test="`board-flow-zone-${z.stage.id}`">
        <rect :x="z.x" :y="z.y" :width="z.w" :height="z.h" rx="10" class="board-flow__frame" />
        <text :x="z.x + 12" :y="z.y + 20" class="board-flow__zone-label">{{ z.stage.label }}</text>
        <g class="board-flow__fold" role="button" tabindex="0" :aria-expanded="!z.folded" :aria-label="`${z.folded ? 'Déplier' : 'Replier'} ${z.stage.label}`" :data-test="`board-flow-fold-${z.stage.id}`" @click="emit('fold', z.stage.id)" @keydown.enter="emit('fold', z.stage.id)">
          <rect :x="z.x + z.w - 34" :y="z.y + 4" width="28" height="24" rx="6" class="board-flow__fold-hit" />
          <text :x="z.x + z.w - 20" :y="z.y + 20" text-anchor="middle" class="board-flow__zone-label">{{ z.folded ? "▸" : "▾" }}</text>
        </g>
        <g v-if="z.folded" class="board-flow__stack" :transform="`translate(${z.x + FLOW_ZONE.side},${z.y + FLOW_ZONE.head})`">
          <rect :width="FLOW_BOX.w" :height="FLOW_BOX.h" rx="8" class="board-flow__box" />
          <text :x="FLOW_BOX.w / 2" y="21" text-anchor="middle" class="board-flow__label">{{ z.stage.states.length }} étape{{ z.stage.states.length > 1 ? "s" : "" }}</text>
          <text :x="FLOW_BOX.w / 2" y="37" text-anchor="middle" class="board-flow__id">{{ z.at }}</text>
        </g>
      </g>
      <g v-for="l in layout.links" :key="l.key" class="board-flow__link" :data-lit="l.lit || undefined" :data-back="l.edge.back || undefined" :data-selected="selected === l.key || undefined" :data-test="`board-flow-link-${l.key}`">
        <path :d="l.d" class="board-flow__line" marker-end="url(#board-flow-arrow)" />
        <path v-if="!l.stage" :d="l.d" class="board-flow__hit" role="button" tabindex="0" :aria-label="`${l.edge.source} vers ${l.edge.target}`" @click="pick(l.key)" @keydown.enter="pick(l.key)" />
      </g>
      <g v-for="n in layout.nodes" :key="n.state.id" class="board-flow__node" :transform="`translate(${n.x},${n.y})`" :data-lit="n.lit || undefined" :data-end="n.state.end || undefined"
         :data-start="n.state.start || undefined" :data-selected="selected === n.state.id || undefined" role="button" tabindex="0" :aria-pressed="selected === n.state.id"
         :data-test="`board-flow-state-${n.state.id}`" @click="pick(n.state.id)" @keydown.enter="pick(n.state.id)">
        <rect :width="FLOW_BOX.w" :height="FLOW_BOX.h" rx="8" class="board-flow__box" />
        <text :x="FLOW_BOX.w / 2" y="21" text-anchor="middle" class="board-flow__label">{{ n.state.label }}</text>
        <text :x="FLOW_BOX.w / 2" y="37" text-anchor="middle" class="board-flow__id">{{ n.state.id }}{{ n.state.anywhere ? " · de partout" : "" }}{{ n.state.needs.length ? " · 🔒" : "" }}</text>
      </g>
    </svg>
  </section>
</template>
