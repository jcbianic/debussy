<script setup lang="ts">
// What the Board brick says of the state or the link selected in the workflow, in words, and the way to its place in the draft.
// Then what it takes to enter it, and to go to each state its box opens, as lists by hand (the Director's, the handler's, the sub-cards': an icon per condition, the line of the file that asks it) and who steps in on it, level by level: on it, through its type, on the whole board. Drawn in the page's rail.
// Presenter: the page holds the selection and moves the editor's cursor (`reveal`).
import type { Voice } from "~/utils/persona";
import type { BoardFlow } from "../../utils/boards";

const props = defineProps<{ flow: BoardFlow | null; selected: string; type: string; director: Voice }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const tongue = useTongue();
const facts = computed(() => (props.flow ? flowFacts(props.flow, props.selected, tongue.value) : null));
const state = computed(() => props.flow?.states.find((x) => x.id === props.selected) ?? null);
const presence = computed(() => (props.flow && state.value ? flowPresence(props.flow, state.value, props.type) : []));
const at = (level: string) => presence.value.filter((p) => p.level === level);
const voice = (agent: string) => flowVoice(props.flow!, agent, props.director);
// What it takes to enter the state, then what it takes to go to each state its box opens.
const gate = computed(() => (props.flow && state.value ? flowGate(props.flow, state.value, props.type) : []));
const exits = computed(() => (props.flow && state.value ? flowExits(props.flow, state.value.id, props.type).filter((x) => x.id !== state.value!.id).map((x) => ({ state: x, gate: flowGate(props.flow!, x, props.type) })) : []));
const blocks = computed(() => (state.value ? [{ state: state.value, gate: gate.value, exit: false }, ...exits.value.map((e) => ({ ...e, exit: true }))] : []));
const made = computed(() => (props.flow?.states.some((x) => x.produces.length) ? (state.value?.produces ?? null) : null));
const HAND = { director: { icon: "i-lucide-gavel" }, handler: { icon: "i-lucide-route" }, children: { icon: "i-lucide-layers" } } as const;
</script>

<template>
  <div class="board-flow-facts" data-test="board-flow-facts">
    <p v-if="!facts" class="board-none">{{ t('board.flowFacts.none') }}</p>
    <template v-else>
      <h3>{{ facts.title }}</h3>
      <ul class="facts-ul"><li v-for="l in facts.lines" :key="l">{{ l }}</li></ul>
      <template v-if="state && flow">
        <p class="who-h"><UIcon name="i-lucide-door-open" class="icon-s" />{{ t('board.flowFacts.gate.title') }}</p>
        <template v-for="b in blocks" :key="b.state.id">
        <ul v-if="b.gate.length" class="gate-list" :data-test="b.exit ? 'board-gate-exit' : 'board-gate'" :data-opens="b.exit ? b.state.id : undefined">
            <li v-if="b.exit" class="gate-list__by" data-test="board-gate-title"><UIcon name="i-lucide-door-open" class="icon-s" />{{ t('board.flowFacts.gate.exit', { state: b.state.label }) }}</li>
          <template v-for="g in b.gate" :key="g.hand">
            <li class="gate-list__by" data-test="board-gate-hand"><UIcon :name="HAND[g.hand].icon" class="icon-s" />{{ g.hand === 'director' ? t('board.flowFacts.gate.by.director') : g.hand === 'handler' ? t('board.flowFacts.gate.by.handler') : t('board.flowFacts.gate.by.children') }}</li>
            <li v-for="(r, i) in g.rows" :key="`${g.hand}${i}`" :data-k="r.kind" :data-same="r.same ? '' : undefined" data-test="board-gate-row">
              <span v-if="r.kind === 'decision'" class="dir" :data-same="r.same ? '' : undefined"><BasePersonaFace :voice="director" size="m" /><span class="dir__g"><UIcon name="i-lucide-gavel" /></span></span>
              <span v-else class="gdisc" :data-k="r.kind"><UIcon :name="r.kind === 'children' ? 'i-lucide-layers' : r.kind === 'tested' ? 'i-lucide-check-check' : (FLOW_FORM_ICONS[r.form] ?? FLOW_FORM_ICONS.file)" /></span>
              <span>
                <b v-if="r.kind === 'decision'">{{ t('board.flowFacts.gate.decision', { label: r.label, option: r.option }) }}</b>
                <b v-else-if="r.kind === 'demand'">{{ t('board.flowFacts.gate.demand', { label: r.label }) }}</b>
                <b v-else-if="r.kind === 'children'">{{ t('board.flowFacts.gate.children') }}</b>
                <b v-else-if="r.kind === 'tested'">{{ t('board.flowFacts.gate.tested') }}</b>
                <b v-else>{{ r.label }}</b>
                <small v-if="r.kind === 'decision'">{{ r.same ? t('board.flowFacts.who.same', { state: r.same }) : t('board.flowFacts.gate.opens', { state: b.state.label }) }}{{ r.judges.length ? t('board.flowFacts.gate.judges', { judges: r.judges.map((j) => `« ${j} »`).join(', ') }) : '' }}</small>
                <small v-else-if="r.kind === 'demand'">{{ t('board.flowFacts.gate.demandBy') }}</small>
                <small v-else-if="r.kind === 'children'">{{ t('board.flowFacts.gate.childrenBy') }}</small>
                <small v-else-if="r.kind === 'artifact'">{{ t('board.flowFacts.gate.artifactBy') }}</small>
                <code>{{ r.code }}</code>
              </span>
            </li>
          </template>
        </ul>
        <p v-else-if="!b.exit" class="gate-list__none" data-test="board-gate-none">{{ b.state.start ? t('board.flowFacts.gate.born') : t('board.flowFacts.gate.nothing') }}</p>
        </template>
        <div v-if="made" data-test="board-flow-made">
          <p class="who-h"><UIcon name="i-lucide-package" class="icon-s" />{{ t('board.flowFacts.made.title') }}</p>
          <template v-if="made.length">
            <ul class="gate-list">
              <li v-for="p in made" :key="p.id" data-test="board-made-row">
                <span class="gdisc"><UIcon :name="FLOW_FORM_ICONS[p.form] ?? FLOW_FORM_ICONS.file" /></span>
                <span><b>{{ p.label }}</b><code>{{ p.id }}</code></span>
              </li>
            </ul>
            <p class="made-note">{{ t('board.flowFacts.made.note') }}</p>
          </template>
          <p v-else class="gate-list__none" data-test="board-made-none">{{ t('board.flowFacts.made.none') }}</p>
        </div>
        <p class="who-h"><UIcon name="i-lucide-users" class="icon-s" />{{ t('board.flowFacts.who.title') }}</p>
        <ul class="who-list" data-test="board-flow-who">
          <template v-for="p in at('state')" :key="p.agent">
            <li v-if="p.kind === 'director'" class="who-list__dir">
              <span class="dir" :data-same="p.verdicts.every((v) => v.same) ? '' : undefined"><BasePersonaFace :voice="director" size="m" /><span class="dir__g"><UIcon name="i-lucide-gavel" /></span></span>
              <span>
                <b>{{ t('board.flow.who.you') }}</b>
                <span v-if="p.verdicts.some((v) => !v.same && v.options.length)" class="who-list__opts"><template v-for="(o, i) in p.verdicts.find((v) => !v.same)!.options" :key="o.label">{{ i ? ' · ' : '' }}<b v-if="o.green">{{ o.label }}</b><template v-else>{{ o.label }}</template></template></span>
              </span>
              <small>{{ p.verdicts.map((v) => (v.same ? t('board.flowFacts.who.same', { state: v.same }) : `« ${v.label} »`)).join(', ') }}</small>
            </li>
            <li v-else><BasePersonaFace :voice="voice(p.agent)" class="face" :data-kind="p.kind" size="m" /><NuxtLink :to="agentPath(p.agent)">{{ voice(p.agent).name }}</NuxtLink><small>{{ p.kind === 'post' ? t('board.flowFacts.who.post') : t('board.flowFacts.who.recruit') }}</small></li>
          </template>
          <li v-if="!at('state').length" class="who-list__empty">{{ t('board.flowFacts.who.none') }}</li>
          <template v-if="at('type').length">
            <li class="who-list__sep"><UIcon name="i-lucide-route" class="icon-s" />{{ t('board.flowFacts.who.byType') }}</li>
            <li v-for="p in at('type')" :key="p.agent" data-far><BasePersonaFace :voice="voice(p.agent)" class="face" data-kind="post" size="m" /><NuxtLink :to="agentPath(p.agent)">{{ voice(p.agent).name }}</NuxtLink><small>{{ t('board.flowFacts.who.handler', { types: p.types.join(', ') }) }}</small></li>
          </template>
          <li class="who-list__sep"><UIcon name="i-lucide-kanban" class="icon-s" />{{ t('board.flowFacts.who.board') }}</li>
          <li v-for="p in at('board')" :key="p.agent" data-far><BasePersonaFace :voice="voice(p.agent)" class="face" data-kind="post" size="m" /><NuxtLink :to="agentPath(p.agent)">{{ voice(p.agent).name }}</NuxtLink><small>{{ t('board.flowFacts.who.steward') }}</small></li>
        </ul>
      </template>
      <UButton v-if="facts.line" size="sm" color="neutral" variant="outline" icon="i-lucide-text-cursor" :label="t('board.flowFacts.reveal')" data-test="board-flow-reveal" @click="$emit('reveal', facts.line)" />
    </template>
  </div>
</template>
