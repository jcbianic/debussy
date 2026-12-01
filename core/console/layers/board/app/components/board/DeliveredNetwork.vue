<script setup lang="ts">
// The network of a board's delivered (ADR 0111): a node per card, a hull per theme with its name and count, a line from each mother to her daughters
// (dotted from an origin `card:<n>`), the mothers not delivered drawn hollow. The layout is the model's (`layoutNetwork`, fixed seed: same data, same picture),
// computed once per read. A node is a link to its card's page, so the keyboard reaches it; hovering or focusing it shows the card and lights its neighbours.
// The zoom and the pan are this presenter's own state, and touch no read. Presenter.

const props = defineProps<{ delivered: BoardDelivered; axis?: boolean }>();
const tongue = useTongue();
const { t } = useI18n();
const { dayTime } = useFormat();

const tiles = computed(() => deliveredTiles(props.delivered, tongue.value));
const tintOf = computed(() => new Map(tiles.value.map((x) => [x.theme, x.tint])));
const nameOf = computed(() => new Map(tiles.value.map((x) => [x.theme, x.name])));
// With the release axis (T4) and a reading, the layout puts a column per release; without a reading (the lens not read, or GitHub mute) the axis is not drawn.
const net = computed(() => layoutNetwork(props.delivered.cards, props.delivered.parents, props.delivered.themes, { seed: 1, axis: props.axis ? releaseAxis(props.delivered) : undefined }));
const columnName = (release: string) => (release === "unreleased" ? t("board.delivered.release.unreleased") : release === "none" ? t("board.delivered.release.none") : release);
const cardOf = computed(() => new Map(props.delivered.cards.map((c) => [c.id, c])));
const count = (kind: "parent" | "origin") => net.value.links.filter((l) => l.kind === kind).length;
const hullPath = (points: { x: number; y: number }[]) => `M${points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join("L")}Z`;

// Zoom and pan: a transform of the drawing, local to this view.
const scale = ref(1), tx = ref(0), ty = ref(0);
const world = computed(() => `translate(${tx.value} ${ty.value}) scale(${scale.value})`);
const zoom = (by: number) => {   // about the centre of the drawing
  const next = Math.min(8, Math.max(0.5, scale.value * by));
  const k = next / scale.value, cx = net.value.width / 2, cy = net.value.height / 2;
  tx.value = cx - (cx - tx.value) * k; ty.value = cy - (cy - ty.value) * k; scale.value = next;
};
const fit = () => { scale.value = 1; tx.value = 0; ty.value = 0; };
let drag: { x: number; y: number } | null = null;
const down = (e: PointerEvent) => { if ((e.target as Element).closest("a")) return; drag = { x: e.clientX, y: e.clientY }; };
const move = (e: PointerEvent) => { if (!drag) return; tx.value += e.clientX - drag.x; ty.value += e.clientY - drag.y; drag = { x: e.clientX, y: e.clientY }; };
const up = () => { drag = null; };
const wheel = (e: WheelEvent) => zoom(e.deltaY < 0 ? 1.2 : 1 / 1.2);

// Hover: the card pointed at, and the ids it is linked to.
const hovered = ref(0);
const hoveredCard = computed(() => cardOf.value.get(hovered.value));
const neighbours = computed(() => new Set(net.value.links.flatMap((l) => (l.from === hovered.value ? [l.to] : l.to === hovered.value ? [l.from] : []))));
const state = (id: number) => (!hovered.value ? undefined : id === hovered.value ? "on" : neighbours.value.has(id) ? "near" : "off");
const lit = (from: number, to: number) => (!hovered.value ? undefined : from === hovered.value || to === hovered.value ? "on" : "off");
</script>

<template>
  <div class="delivered-network" data-test="board-delivered-network">
    <svg :viewBox="`0 0 ${net.width} ${net.height}`" class="delivered-network__svg" role="group" :aria-label="t('board.delivered.network.label')"
         @pointerdown="down" @pointermove="move" @pointerup="up" @pointerleave="up" @wheel.prevent="wheel">
      <g :transform="world" data-test="network-world">
        <g v-for="c in net.columns" :key="c.release" class="delivered-network__column" data-test="network-column">
          <rect :x="c.x0" y="0" :width="c.x1 - c.x0" :height="net.height" />
          <text :x="c.x" y="14" text-anchor="middle">
            <tspan data-test="network-column-name">{{ columnName(c.release) }}</tspan>
            <tspan class="num" dx="6" data-test="network-column-count">{{ c.count }}</tspan>
          </text>
        </g>
        <g v-for="h in net.hulls" :key="h.theme" class="delivered-network__hull" :data-tint="tintOf.get(h.theme)" data-test="network-hull">
          <path :d="hullPath(h.points)" />
          <text :x="h.label.x" :y="h.label.y" text-anchor="middle">
            <tspan data-test="network-hull-name">{{ nameOf.get(h.theme) }}</tspan>
            <tspan class="num" dx="6" data-test="network-hull-count">{{ h.count }}</tspan>
          </text>
        </g>
        <line v-for="l in net.links" :key="`${l.kind}-${l.from}-${l.to}`" class="delivered-network__link" :data-kind="l.kind" :data-lit="lit(l.from, l.to)"
              :x1="l.x1" :y1="l.y1" :x2="l.x2" :y2="l.y2" />
        <circle v-for="g in net.ghosts" :key="g.id" class="delivered-network__ghost" :cx="g.x" :cy="g.y" :r="net.radius" data-test="network-ghost">
          <title>{{ t('board.delivered.cardNo', { n: g.id }) }}</title>
        </circle>
        <NuxtLink v-for="n in net.nodes" :key="n.id" :to="cardPath({ id: n.id })" class="delivered-network__node" :data-tint="tintOf.get(n.theme)" :data-state="state(n.id)"
                  :aria-label="`${t('board.delivered.cardNo', { n: n.id })} · ${cardOf.get(n.id)?.title}`" data-test="network-node"
                  @mouseover="hovered = n.id" @mouseout="hovered = 0" @focusin="hovered = n.id" @focusout="hovered = 0">
          <circle :cx="n.x" :cy="n.y" :r="net.radius" />
        </NuxtLink>
      </g>
    </svg>
    <div class="delivered-network__tools">
      <button type="button" :aria-label="t('board.delivered.network.zoomIn')" data-test="network-zoom-in" @click="zoom(1.25)">+</button>
      <button type="button" :aria-label="t('board.delivered.network.zoomOut')" data-test="network-zoom-out" @click="zoom(0.8)">−</button>
      <button type="button" data-test="network-fit" @click="fit">{{ t('board.delivered.network.fit') }}</button>
    </div>
    <div v-if="hoveredCard" class="delivered-network__hover" data-test="network-hover">
      <b class="num">{{ t('board.delivered.cardNo', { n: hoveredCard.id }) }}</b>
      <span>{{ hoveredCard.title }}</span>
      <span class="delivered-network__hover-meta">{{ nameOf.get(hoveredCard.theme) }} · {{ dayTime(hoveredCard.delivered_at) }}</span>
    </div>
    <ul class="delivered-network__legend" data-test="network-legend">
      <li data-test="network-legend-parent"><i class="delivered-network__key" data-kind="parent" />{{ t('board.delivered.network.parent', { n: count('parent') }, count('parent')) }}</li>
      <li data-test="network-legend-origin"><i class="delivered-network__key" data-kind="origin" />{{ t('board.delivered.network.origin', { n: count('origin') }, count('origin')) }}</li>
    </ul>
  </div>
</template>
