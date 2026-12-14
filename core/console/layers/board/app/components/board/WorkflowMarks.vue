<script setup lang="ts">
// What a state's box carries on the drawing, in the box's own coordinates (the SVG group of its node). On its bottom edge, to the left: its exit, the gates of the states it opens
// (those a card is given here to go on), each from the left, the Director's mark first (a tab with his face, naming the verdict; dimmed and dashed when the gate only asks
// again one that an earlier gate asked; compact, the face alone), then a disc per piece the gate takes, in the icon of its form, dashed for what the Director may demand.
// Each mark says the state it opens (`data-opens`). On its bottom edge, to the right: the faces of who stands on it, three at most, else two and `+N`; compact, one and `+N`.
// Presenter: the page holds the agent lit, and what the Board brick drew (`flow`) holds the rest.
import type { Voice } from "~/utils/persona";
import type { BoardFlow, WorkflowState } from "../../utils/boards";

const props = defineProps<{ flow: BoardFlow; state: WorkflowState; type: string; lit: string; compact: boolean; director: Voice }>();
const { t } = useI18n();
const HOLD = { w: FLOW_BOX.w, h: FLOW_BOX.h, step: 21, disc: 9.5, face: 17 };
const pieceTip = (p: ReturnType<typeof flowPieces>[number]) => (p.kind === "demand" ? t("board.flow.piece.demand", { label: p.label }) : p.kind === "children" ? t("board.flow.piece.by.children", { label: t("board.flow.piece.children") }) : p.kind === "tested" ? t("board.flow.piece.tested") : t("board.flow.piece.by.handler", { label: p.label }));
const people = computed(() => flowWho(props.state));
const shown = computed(() => {
  const max = props.compact ? 1 : 3;
  return people.value.length > max ? people.value.slice(0, props.compact ? 1 : 2) : people.value;
});
const more = computed(() => people.value.slice(shown.value.length));
const slots = computed(() => shown.value.length + (more.value.length ? 1 : 0));
const at = (i: number) => HOLD.w - 16 - (slots.value - 1 - i) * HOLD.face;
// The marks of the exit, laid from the left: per state opened, its tabs then its discs. They end before the faces of who stands on the state: else the tabs fall back to the face alone and the discs overlap.
const exit = computed(() => {
  const gates = flowExits(props.flow, props.state.id, props.type).map((to) => ({ to, verdicts: flowVerdicts(props.flow, to.id, props.type), pieces: flowPieces(to) }));
  const limit = people.value.length ? at(0) - 13 : HOLD.w + 8;
  const lay = (face: boolean, step: number) => {
    let x = -8, i = 0;
    const tabs: { v: ReturnType<typeof flowVerdicts>[number]; opens: string; w: number; x: number; tip: string }[] = [];
    const pieces: (ReturnType<typeof flowPieces>[number] & { i: number; x: number; opens: string; tip: string; icon: string })[] = [];
    for (const { to, verdicts, pieces: given } of gates) {
      for (const v of verdicts) {
        const w = props.compact || face ? 20 : 30 + v.label.length * 5.4;
        tabs.push({ v, opens: to.id, w, x, tip: v.same ? t("board.flow.tab.sameTip", { state: v.same, verdict: v.label, target: to.label }) : t("board.flow.tab.tip", { verdict: v.label, state: to.label }) });
        x += w + 4;
      }
      for (const p of given) {
        pieces.push({ ...p, i: i++, x: x + HOLD.disc, opens: to.id, tip: pieceTip(p), icon: p.kind === "children" ? "layers" : p.kind === "tested" ? "checks" : formIcon(p.form) });
        x += step;
      }
    }
    return { tabs, pieces, end: pieces.length ? pieces.at(-1)!.x + HOLD.disc : x - 4 };
  };
  const full = lay(false, HOLD.step);
  if (full.end <= limit) return full;
  const n = gates.reduce((sum, g) => sum + g.pieces.length, 0), tabs = lay(true, HOLD.step);
  const free = limit - (tabs.pieces[0] ? tabs.pieces[0].x - HOLD.disc : tabs.end);
  return lay(true, n > 1 ? Math.max(8, Math.min(HOLD.step, (free - 2 * HOLD.disc) / (n - 1))) : HOLD.step);
});
const voice = (agent: string) => flowVoice(props.flow, agent, props.director);
const name = (agent: string) => voice(agent).name;
// An image that does not load gives way to the initial: those that failed, by their URL. An error before the page is alive is lost, so each image drawn is probed once mounted.
const failed = reactive(new Set<string>());
const drawn = (href: string | null | undefined) => !!href && !failed.has(href);
onMounted(() => { for (const href of [props.director.face, ...shown.value.map((p) => voice(p.agent).face)]) if (href) probeFace(href, () => failed.add(href)); });
</script>

<template>
  <g v-for="m in exit.tabs" :key="m.opens + m.v.label" class="dtab" :data-same="m.v.same ? '' : undefined" :data-opens="m.opens" :data-lit="lit === DIRECTOR || undefined" :data-test="`board-flow-verdict-${state.id}`" :transform="`translate(${m.x},${HOLD.h - 10})`">
    <title>{{ m.tip }}</title>
    <rect v-if="!compact" :width="m.w" height="20" rx="10" />
    <circle cx="10" cy="10" r="10" />
    <image v-if="drawn(director.face)" :href="director.face!" x="1.75" y="1.75" width="16.5" height="16.5" clip-path="url(#board-flow-face)" @error="failed.add(director.face!)" />
    <text v-else x="10" y="14" text-anchor="middle" class="board-flow__initial">{{ initialOf(director.name) }}</text>
    <text v-if="!compact" x="25" y="14">{{ m.v.label }}</text>
  </g>
  <g v-for="p in exit.pieces" :key="p.i" class="gate" :data-k="p.kind" :data-opens="p.opens" :data-test="`board-flow-piece-${state.id}-${p.i}`" :transform="`translate(${p.x},${HOLD.h})`">
    <title>{{ p.tip }}</title>
    <circle :r="HOLD.disc" />
    <g class="gi" :transform="`translate(-5.5,-5.5) scale(${11 / 24})`"><component :is="part.tag" v-for="(part, k) in iconParts(p.icon)" :key="k" v-bind="part.attrs" /></g>
  </g>
  <g v-for="(p, i) in shown" :key="p.agent" class="fx" :data-kind="p.kind" :data-lit="lit === p.agent || undefined" :data-test="`board-flow-face-${state.id}-${p.agent}`" :transform="`translate(${at(i)},${HOLD.h})`">
    <title>{{ p.kind === "post" ? t("board.flow.face.post", { name: name(p.agent) }) : t("board.flow.face.recruit", { name: name(p.agent) }) }}</title>
    <circle r="13" class="fx__ground" />
    <image v-if="drawn(voice(p.agent).face)" :href="voice(p.agent).face!" x="-11" y="-11" width="22" height="22" clip-path="url(#board-flow-face)" @error="failed.add(voice(p.agent).face!)" />
    <text v-else y="4" text-anchor="middle" class="board-flow__initial">{{ initialOf(name(p.agent)) }}</text>
    <circle r="11" class="fx__ring" />
    <g v-if="p.kind === 'post'" class="fx__badge" transform="translate(-11,-9)"><circle r="7.5" /><path transform="translate(-5,-5) scale(.42)" vector-effect="non-scaling-stroke" :d="iconParts('flag')[0]!.attrs.d" /></g>
  </g>
  <g v-if="more.length" class="fx-more" :data-test="`board-flow-more-${state.id}`" :transform="`translate(${at(shown.length) - 4},${HOLD.h - 10})`">
    <title>{{ more.map((p) => name(p.agent)).join(", ") }}</title>
    <rect width="26" height="20" rx="10" />
    <text x="13" y="14" text-anchor="middle">{{ t("board.flow.more", { n: more.length }) }}</text>
  </g>
</template>
