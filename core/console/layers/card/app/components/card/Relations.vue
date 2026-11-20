<script setup lang="ts">
// A card's relations as a star: the handler at the centre, the Director on top, the delegations on the right in the order they came
// in (the brick's `relations`; the layout is `cardRelationsLayout`). A click on a bubble or a line asks for that exchange (`select`), a
// click on the centre is named too (the dashboard takes it as letting go). A double-click or Enter on a delegation asks to make it the centre
// (`recentre`), a click on the breadcrumb too; Backspace, Alt+← and Escape (when nothing is chosen) ask to go one step up (`up`), Escape
// first lets go of a choice. The keys are caught on the graph while the focus is in it, none on the page (ADR 0031). It draws what it is
// given and reads nothing: the page reads, the dashboard holds the choice, the centre and the panel. Nothing moves for good: the active one has a fixed ring and a dashed line, and rings three times when it starts.
import type { CardRelationsRead } from "../../utils/cardRelations";

const props = defineProps<{ relations: CardRelationsRead; centre: string; selected: string | null }>();
const { zone } = useFormat();
const emit = defineEmits<{ select: [key: string | null]; recentre: [key: string]; up: [] }>();

const stage = ref<HTMLElement | null>(null);
const width = ref(0);
let sizer: ResizeObserver | undefined;
watch(stage, (e) => {
  sizer?.disconnect();
  if (!e) return;
  sizer = new ResizeObserver(([entry]) => { if (entry) width.value = Math.round(entry.contentRect.width); });
  sizer.observe(e);
}, { flush: "post" });
onBeforeUnmount(() => sizer?.disconnect());

const layout = computed(() => cardRelationsLayout(props.relations, props.centre, width.value));
const parties = computed(() => new Map(props.relations.parties.map((p) => [p.key, p])));
const bubbles = computed(() => layout.value.nodes.flatMap((n, i) => {
  const p = parties.value.get(n.key);
  if (!p) return [];
  const full = cardRelationsLabel(props.relations, props.centre, n.key, zone.value);
  const state = cardPartyState(p), mark = cardPartyMark(p), d = n.r * 0.74;
  return [{
    ...n, i, p, hue: cardPartyHue(p), state, mark, d, face: p.has_face && p.agent ? agentFaceUrl(p.agent) : "",
    lines: full.slice(0, n.label.lines), aria: cardRelationsAria(props.relations, props.centre, n.key),
    tip: [...full, [CARD_STATE_WORD[state]].filter(Boolean)].flat().join("\n"),
    dim: props.selected !== null && props.selected !== props.centre && n.key !== props.centre && n.key !== props.selected,
  }];
}));
const edges = computed(() => layout.value.edges.map((e) => ({ ...e, hue: cardPartyHue(parties.value.get(e.key)), dim: props.selected !== null && props.selected !== props.centre && e.key !== props.selected })));
const trail = computed(() => cardRelationsTrail(props.relations, props.centre));
const note = computed(() => cardRelationsNote(props.relations, props.centre));
const legend = computed(() => cardRelationsLegend(props.relations, props.centre));

const ask = (key: string | null) => emit("select", key);
/** The Director and the centre itself are not taken to the centre. */
const recentre = (key: string) => { if (key !== DIRECTOR && key !== props.centre) emit("recentre", key); };
const onKey = (e: KeyboardEvent, key: string) => {
  if (e.key === " ") { e.preventDefault(); ask(key); }
  else if (e.key === "Enter") { e.preventDefault(); recentre(key); }
};
const onGraphKey = (e: KeyboardEvent) => {
  if (e.key === "Escape") { if (props.selected !== null) ask(null); else emit("up"); }
  else if (e.key === "Backspace" || (e.key === "ArrowLeft" && e.altKey)) { e.preventDefault(); emit("up"); }
};
// The focus follows the centre when the move came from here (a gesture on the graph, the breadcrumb, the panel's button).
watch(() => props.centre, async () => {
  const mine = (stage.value?.closest(".card-rel") ?? stage.value)?.contains(document.activeElement) || document.activeElement === document.body;
  await nextTick();
  if (mine) stage.value?.querySelector<SVGElement>("[data-center]")?.focus({ preventScroll: true });
}, { flush: "pre" });
const y = (side: string, n: number, i: number, running: boolean) =>
  side === "below" ? n + (running ? 22 : 15) + i * 14 : side === "top" ? -n - 10 - (2 - i) * 14 : n + 20 + i * 15;
</script>

<template>
  <div class="card-rel__stage" data-test="relations" :data-compact="layout.compact || undefined">
    <div class="card-rel__bar">
      <nav aria-label="Fil d'Ariane">
        <ol class="card-rel__crumbs" data-test="relations-crumbs">
          <li v-for="(p, i) in trail" :key="p.key">
            <span v-if="i === trail.length - 1" aria-current="location">{{ p.name }}<small v-if="p.persona"> {{ p.persona }}</small></span>
            <button v-else type="button" data-test="relations-crumb" :data-key="p.key" @click="recentre(p.key)">{{ p.name }}</button>
          </li>
        </ol>
      </nav>
      <span class="card-rel__keys"><kbd>clic</kbd> l'échange · <kbd>double-clic</kbd> / <kbd>Entrée</kbd> centrer · <kbd>⌫</kbd> <kbd>Échap</kbd> remonter</span>
    </div>
    <div ref="stage" class="card-rel__sizer">
      <svg class="card-rel__svg" :viewBox="layout.viewBox.map((v) => v.toFixed(1)).join(' ')" role="group" aria-label="Relations de l'agent au centre" @keydown="onGraphKey">
        <g
          v-for="e in edges" :key="`e-${e.key}`" class="card-rel__edge" :data-key="e.key" :data-hue="e.hue" :data-live="e.live || undefined"
          :data-selected="e.key === selected || undefined" :data-dim="e.dim || undefined" data-test="relations-edge" @click="ask(e.key)"
        >
          <line class="card-rel__line" :x1="e.x1" :y1="e.y1" :x2="e.x2" :y2="e.y2" :stroke-width="e.width + (e.key === selected ? 1.5 : 0)" />
          <line class="card-rel__hit" :x1="e.x1" :y1="e.y1" :x2="e.x2" :y2="e.y2" />
        </g>
        <g
          v-for="b in bubbles" :key="b.key" class="card-rel__node" :data-key="b.key" :data-slot="b.slot" :data-hue="b.hue" :data-state="b.state"
          :data-center="b.slot === 'centre' || undefined" :data-dim="b.dim || undefined" tabindex="0" role="button" :aria-label="b.aria"
          :transform="`translate(${b.x.toFixed(1)} ${b.y.toFixed(1)})`" data-test="relations-node" @click="ask(b.key)" @dblclick="recentre(b.key)" @keydown="onKey($event, b.key)"
        >
          <title>{{ b.tip }}</title>
          <circle v-if="b.slot === 'centre'" class="card-rel__halo" :r="b.r + 7" />
          <circle v-if="b.state === 'running'" class="card-rel__breath" :r="b.r + 5" data-test="relations-breath" />
          <clipPath :id="`card-rel-clip-${b.i}`"><circle :r="Math.max(0.1, b.r - 1.5)" /></clipPath>
          <circle class="card-rel__disc" :r="b.r" />
          <g :clip-path="`url(#card-rel-clip-${b.i})`">
            <image v-if="b.face" :href="b.face" :x="-b.r" :y="-b.r" :width="2 * b.r" :height="2 * b.r" preserveAspectRatio="xMidYMid slice" />
            <g v-else class="card-rel__glyph" :transform="`scale(${b.r / 20})`" data-test="relations-glyph"><circle cx="0" cy="-6" r="6" /><path d="M-11 12a11 9 0 0 1 22 0z" /></g>
          </g>
          <circle class="card-rel__rim" :r="b.r" />
          <g v-if="b.state === 'done'" class="card-rel__check" :transform="`translate(${b.d.toFixed(1)} ${b.d.toFixed(1)})`" data-test="relations-done"><circle r="8" /><path d="M-3.5 0l2.4 2.4 4.6-4.8" /></g>
          <g v-if="b.p.entered" class="card-rel__num" :transform="`translate(${b.d.toFixed(1)} ${(-b.d).toFixed(1)})`"><circle r="9" /><text data-test="relations-entered">{{ b.p.entered }}</text></g>
          <g v-if="b.slot === 'top' && b.key !== DIRECTOR" class="card-rel__up" :transform="`translate(${b.r + 44} 0)`" data-test="relations-up" @click.stop="emit('up')" @dblclick.stop><rect x="-38" y="-9" width="76" height="18" rx="9" /><text>↖ remonter</text></g>
          <g v-if="b.p.sessions > 1" class="card-rel__badge" :transform="`translate(${(-b.r * 0.5).toFixed(1)} ${(-b.r - 8).toFixed(1)})`"><rect x="-30" y="-9" width="60" height="18" rx="9" /><text data-test="relations-sessions">{{ b.p.sessions }} sessions</text></g>
          <template v-if="b.lines.length">
            <template v-if="b.label.side === 'right'">
              <text v-for="(t, k) in b.lines" :key="k" :class="`card-rel__l${k + 1}`" :x="b.r + 10" :y="((k - (b.lines.length - 1) / 2) * 14 + 4).toFixed(1)">{{ t }}<tspan v-if="!k && b.mark" dx="6" :class="b.state === 'running' ? 'card-rel__live' : 'card-rel__l3'">{{ b.mark }}</tspan></text>
            </template>
            <template v-else>
              <rect v-if="b.slot === 'centre'" class="card-rel__lblbg" x="-125" :y="b.r + 6" width="250" :height="b.lines.length * 15 + 6" rx="4" />
              <text v-for="(t, k) in b.lines" :key="k" :class="`card-rel__l${k + 1}`" text-anchor="middle" :y="y(b.label.side, b.r, k, b.state === 'running').toFixed(1)">{{ t }}<tspan v-if="!k && b.mark" dx="6" :class="b.state === 'running' ? 'card-rel__live' : 'card-rel__l3'">{{ b.mark }}</tspan></text>
            </template>
          </template>
        </g>
      </svg>
      <p v-if="note" class="card-rel__note" data-test="relations-note">{{ note }}</p>
    </div>
    <div class="card-rel__legend" data-test="relations-legend">
      <span v-for="l in legend" :key="l.label" :data-hue="l.hue" data-test="relations-legend-role"><i />{{ l.label }}</span>
      <span>① ordre d'entrée</span><span>aire = coût</span><span>trait = volume d'échange</span><span>anneau fixe : actif</span><span>estompé + ✓ : fait</span>
    </div>
  </div>
</template>
