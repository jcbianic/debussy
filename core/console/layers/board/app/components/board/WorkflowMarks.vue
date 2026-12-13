<script setup lang="ts">
// What a state's box carries on the drawing, in the box's own coordinates (the SVG group of its node). On its top edge: to the left, the Director's mark where
// his verdict opens the state (an tab with his face, naming the verdict; dimmed and dashed when the gate only asks again one that an earlier gate asked, its words
// "same verdict as in …"; compact, the face alone); to the right, a disc per piece the gate takes, in the icon of its form, dashed for what the Director may demand.
// On its bottom edge, to the right: the faces of who stands on it, three at most, else two and `+N`; compact, one and `+N`. Presenter: the page holds the
// agent lit, and what the Board brick drew (`flow`) holds the rest.
import type { Voice } from "~/utils/persona";
import type { BoardFlow, WorkflowState } from "../../utils/boards";

const props = defineProps<{ flow: BoardFlow; state: WorkflowState; type: string; lit: string; compact: boolean; director: Voice }>();
const { t } = useI18n();
const HOLD = { w: FLOW_BOX.w, h: FLOW_BOX.h, step: 21, disc: 9.5, face: 17 };
const pieces = computed(() => {
  const all = flowPieces(props.state), n = all.length, r0 = HOLD.w - 14;
  return all.map((p, i) => ({ ...p, i, x: r0 - (n - 1 - i) * HOLD.step, tip: p.kind === "demand" ? t("board.flow.piece.demand", { label: p.label }) : p.kind === "children" ? t("board.flow.piece.by.children", { label: t("board.flow.piece.children") }) : p.kind === "tested" ? t("board.flow.piece.tested") : t("board.flow.piece.by.handler", { label: p.label }),
    icon: p.kind === "children" ? "layers" : p.kind === "tested" ? "checks" : formIcon(p.form) }));
});
// The Director's tabs, from the pieces leftward: the nearest first, each ending where the next begins.
const tabs = computed(() => {
  let right = pieces.value.length ? pieces.value[0]!.x - HOLD.disc - 5 : HOLD.w - 4;
  return [...flowVerdicts(props.flow, props.state.id, props.type)].reverse().map((v) => {
    const text = v.same ? t("board.flow.tab.same", { state: v.same }) : v.label, w = props.compact ? 20 : 30 + text.length * 5.4, x = Math.min(4, right - w);
    right = x - 4;
    return { ...v, text, w, x, tip: v.same ? t("board.flow.tab.sameTip", { state: v.same, verdict: v.label }) : t("board.flow.tab.tip", { verdict: v.label, state: props.state.label }) };
  }).reverse();
});
const people = computed(() => flowWho(props.state));
const shown = computed(() => {
  const max = props.compact ? 1 : 3;
  return people.value.length > max ? people.value.slice(0, props.compact ? 1 : 2) : people.value;
});
const more = computed(() => people.value.slice(shown.value.length));
const slots = computed(() => shown.value.length + (more.value.length ? 1 : 0));
const at = (i: number) => HOLD.w - 16 - (slots.value - 1 - i) * HOLD.face;
const voice = (agent: string) => flowVoice(props.flow, agent, props.director);
const name = (agent: string) => voice(agent).name;
// An image that does not load gives way to the initial: those that failed, by their URL. An error before the page is alive is lost, so each image drawn is probed once mounted.
const failed = reactive(new Set<string>());
const drawn = (href: string | null | undefined) => !!href && !failed.has(href);
onMounted(() => { for (const href of [props.director.face, ...shown.value.map((p) => voice(p.agent).face)]) if (href) probeFace(href, () => failed.add(href)); });
</script>

<template>
  <g v-for="v in tabs" :key="v.label + v.text" class="dtab" :data-same="v.same ? '' : undefined" :data-lit="lit === DIRECTOR || undefined" :data-test="`board-flow-verdict-${state.id}`" :transform="`translate(${v.x},-12)`">
    <title>{{ v.tip }}</title>
    <rect v-if="!compact" :width="v.w" height="20" rx="10" />
    <circle cx="10" cy="10" r="10" />
    <image v-if="drawn(director.face)" :href="director.face!" x="1.75" y="1.75" width="16.5" height="16.5" clip-path="url(#board-flow-face)" @error="failed.add(director.face!)" />
    <text v-else x="10" y="14" text-anchor="middle" class="board-flow__initial">{{ director.name.charAt(0).toUpperCase() }}</text>
    <text v-if="!compact" x="25" y="14">{{ v.text }}</text>
  </g>
  <g v-for="p in pieces" :key="p.i" class="gate" :data-k="p.kind" :data-test="`board-flow-piece-${state.id}-${p.i}`" :transform="`translate(${p.x},0)`">
    <title>{{ p.tip }}</title>
    <circle :r="HOLD.disc" />
    <g class="gi" :transform="`translate(-5.5,-5.5) scale(${11 / 24})`"><component :is="part.tag" v-for="(part, k) in iconParts(p.icon)" :key="k" v-bind="part.attrs" /></g>
  </g>
  <g v-for="(p, i) in shown" :key="p.agent" class="fx" :data-kind="p.kind" :data-lit="lit === p.agent || undefined" :data-test="`board-flow-face-${state.id}-${p.agent}`" :transform="`translate(${at(i)},${HOLD.h})`">
    <title>{{ p.kind === "post" ? t("board.flow.face.post", { name: name(p.agent) }) : t("board.flow.face.recruit", { name: name(p.agent) }) }}</title>
    <circle r="13" class="fx__ground" />
    <image v-if="drawn(voice(p.agent).face)" :href="voice(p.agent).face!" x="-11" y="-11" width="22" height="22" clip-path="url(#board-flow-face)" @error="failed.add(voice(p.agent).face!)" />
    <text v-else y="4" text-anchor="middle" class="board-flow__initial">{{ name(p.agent).charAt(0).toUpperCase() }}</text>
    <circle r="11" class="fx__ring" />
    <g v-if="p.kind === 'post'" class="fx__badge" transform="translate(-11,-9)"><circle r="7.5" /><path transform="translate(-5,-5) scale(.42)" vector-effect="non-scaling-stroke" :d="iconParts('flag')[0]!.attrs.d" /></g>
  </g>
  <g v-if="more.length" class="fx-more" :data-test="`board-flow-more-${state.id}`" :transform="`translate(${at(shown.length) - 4},${HOLD.h - 10})`">
    <title>{{ more.map((p) => name(p.agent)).join(", ") }}</title>
    <rect width="26" height="20" rx="10" />
    <text x="13" y="14" text-anchor="middle">{{ t("board.flow.more", { n: more.length }) }}</text>
  </g>
</template>
