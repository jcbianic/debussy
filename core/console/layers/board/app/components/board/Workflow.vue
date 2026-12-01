<script setup lang="ts">
// A board's workflow, drawn: a box per state, a curve per `from`, the card types to light one path. What it draws is what the Board brick
// read in the draft (`flow`); a draft that does not read leaves the last drawing and says why (`problem`). Clicking a box or a link
// selects it (`select`, a state id or `source>target`); clicking it again lets it go. A board that groups its states in columns is drawn
// a zone per column, unfolded unless the page lists it in `folded`; its button asks the page to fold it (`fold`, a column id). Each box carries its gate (the Director's mark, a disc per piece)
// and who stands on it (WorkflowMarks); `lit` is the agent chosen in the band (`DIRECTOR` for the Director), the states it stands on stay lit and the rest dim. Presenter: the page holds what is selected, what is folded and what is lit.
import type { Voice } from "~/utils/persona";
import type { BoardFlow } from "../../utils/boards";

const props = defineProps<{ flow: BoardFlow | null; problem: string; selected: string; folded: readonly string[]; lit: string; director: Voice; compact?: boolean }>();
const type = defineModel<string>("type", { required: true });
const emit = defineEmits<{ select: [key: string]; fold: [stage: string]; light: [agent: string] }>();
const { t } = useI18n();
const layout = computed(() => (props.flow ? flowLayout(props.flow, type.value, props.folded) : null));
const tongue = useTongue();
const only = computed(() => (props.flow ? flowLit(props.flow, props.lit) : null));
const handling = computed(() => props.flow?.types.find((x) => x.id === type.value) ?? null);
const named = (agent: string) => flowVoice(props.flow!, agent, props.director);
const burning = (id: string) => !only.value || only.value.has(id);
const types = computed(() => [{ id: "", label: t("board.flow.every") }, ...(props.flow?.types ?? []).map((x) => ({ id: x.id, label: x.label, hint: flowVoice(props.flow!, x.handler, props.director).name, ...(x.handler ? { image: flowVoice(props.flow!, x.handler, props.director).face ?? undefined } : {}) }))]);
const stageName = (id: string) => props.flow?.stages.find((g) => g.id === id)?.label ?? id;
const pick = (key: string) => emit("select", props.selected === key ? "" : key);
</script>

<template>
  <section class="board-flow" data-test="board-flow">
    <BaseNotice v-if="problem" tone="bad" icon="i-lucide-circle-alert" data-test="board-flow-problem">{{ t('board.flow.problem', { problem }) }}</BaseNotice>
    <BoardWorkflowWho v-if="flow" :flow="flow" :lit="lit" :director="director" @light="(agent) => emit('light', lit === agent ? '' : agent)" />
    <div v-if="flow && flow.types.length" class="board-flow__types">
      <BaseSegmented v-model="type" :options="types" :label="t('board.flow.typeLabel')" data-test="board-flow-type" />
      <span v-if="handling && handling.handler" class="flow-handler" :title="t('board.flow.handler.title', { name: named(handling.handler).name, type: handling.id, n: handling.states.length })" data-test="board-flow-handler">
        <UIcon name="i-lucide-route" class="icon-s" /><BaseVoiceFace :voice="named(handling.handler)" />{{ named(handling.handler).name }}<b class="num">{{ handling.states.length }}</b>
      </span>
      <button v-if="lit" type="button" class="lit-tag" :title="t('board.flow.lit.give')" :aria-label="t('board.flow.lit.label', { name: named(lit).name, n: flowLit(flow, lit)!.size }, flowLit(flow, lit)!.size)" data-test="board-flow-lit" @click="emit('light', '')">
        <BaseVoiceFace :voice="named(lit)" />{{ named(lit).name }}<b class="num">{{ flowLit(flow, lit)!.size }}</b><UIcon name="i-lucide-x" class="icon-s" />
      </button>
    </div>
    <p v-if="!layout" class="board-none" data-test="board-flow-none">{{ t('board.flow.none') }}</p>
    <div v-else class="board-flow__scroll"><svg class="board-flow__svg" :viewBox="`0 0 ${layout.width} ${layout.height}`" :width="layout.width" :height="layout.height" role="group" :aria-label="t('board.flow.label')">
      <defs>
        <clipPath id="board-flow-face" clipPathUnits="objectBoundingBox"><circle cx=".5" cy=".5" r=".5" /></clipPath>
        <marker id="board-flow-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L8,4 L0,8 z" class="board-flow__head" /></marker>
      </defs>
      <g v-for="z in layout.zones" :key="z.stage.id" class="board-flow__zone" :data-folded="z.folded || undefined" :data-lit="z.lit || undefined" :data-test="`board-flow-zone-${z.stage.id}`">
        <rect :x="z.x" :y="z.y" :width="z.w" :height="z.h" rx="10" class="board-flow__frame" />
        <text :x="z.x + 12" :y="z.y + 20" class="board-flow__zone-label">{{ z.stage.label }}</text>
        <g class="board-flow__fold" role="button" tabindex="0" :aria-expanded="!z.folded" :aria-label="z.folded ? t('board.flow.unfold', { name: z.stage.label }) : t('board.flow.fold', { name: z.stage.label })" :data-test="`board-flow-fold-${z.stage.id}`" @click="emit('fold', z.stage.id)" @keydown.enter="emit('fold', z.stage.id)">
          <rect :x="z.x + z.w - 34" :y="z.y + 4" width="28" height="24" rx="6" class="board-flow__fold-hit" />
          <text :x="z.x + z.w - 20" :y="z.y + 20" text-anchor="middle" class="board-flow__zone-label">{{ z.folded ? "▸" : "▾" }}</text>
        </g>
        <g v-if="z.folded" :transform="`translate(${z.x + FLOW_ZONE.side},${z.y + FLOW_ZONE.head})`">
          <rect :width="FLOW_BOX.w" :height="FLOW_BOX.h" rx="8" class="board-flow__box" />
          <text :x="FLOW_BOX.w / 2" y="21" text-anchor="middle" class="board-flow__label">{{ t('board.flow.steps', { n: z.stage.states.length }) }}</text>
        </g>
      </g>
      <g v-for="l in layout.links" :key="l.key" class="board-flow__link" :role="l.stage ? 'img' : undefined" :aria-label="l.stage ? t('board.flow.link', { source: stageName(l.edge.source), target: stageName(l.edge.target) }) : undefined" :data-lit="(l.lit && (l.stage || (burning(l.edge.source) && burning(l.edge.target)))) || undefined" :data-back="l.edge.back || undefined" :data-selected="selected === l.key || undefined" :data-test="`board-flow-link-${l.key}`">
        <path :d="l.d" class="board-flow__line" marker-end="url(#board-flow-arrow)" />
        <path v-if="!l.stage" :d="l.d" class="board-flow__hit" role="button" tabindex="0" :aria-label="t('board.flow.link', { source: l.edge.source, target: l.edge.target })" @click="pick(l.key)" @keydown.enter="pick(l.key)" />
      </g>
      <g v-for="n in layout.nodes" :key="n.state.id" class="board-flow__node" :transform="`translate(${n.x},${n.y})`" :data-lit="(n.lit && burning(n.state.id)) || undefined" :data-end="n.state.end || undefined"
         :data-start="n.state.start || undefined" :data-selected="selected === n.state.id || undefined" role="button" tabindex="0" :aria-pressed="selected === n.state.id" :aria-label="flowAria(flow!, n.state, type, director, tongue)" :data-state="n.state.id"
         :data-test="`board-flow-state-${n.state.id}`" @click="pick(n.state.id)" @keydown.enter="pick(n.state.id)">
        <rect :width="FLOW_BOX.w" :height="FLOW_BOX.h" rx="8" class="board-flow__box" />
        <text :x="FLOW_BOX.w / 2" y="21" text-anchor="middle" class="board-flow__label">{{ n.state.label }}</text>
        <text :x="FLOW_BOX.w / 2" y="37" text-anchor="middle" class="board-flow__id">{{ n.state.id }}{{ n.state.anywhere ? t('board.flow.anywhere') : "" }}{{ n.state.entry.length ? " · 🔒" : "" }}</text>
        <BoardWorkflowMarks :flow="flow!" :state="n.state" :type="type" :lit="lit" :compact="!!compact" :director="director" />
      </g>
    </svg></div>
    <BoardWorkflowLegend v-if="layout" :director="director" />
  </section>
</template>
