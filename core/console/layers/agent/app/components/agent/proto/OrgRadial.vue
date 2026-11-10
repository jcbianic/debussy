<script setup lang="ts">
// PROTOTYPE, variant C « Constellation » : the organisation as concentric rings. At the centre the instance's master (for the Director),
// the heads on the first ring, their members on the second, each department a sector of its colour. A face's ring says its assignments
// under way; a dashed arc joins the agents that alternate. A click emits `select`, the page goes to the agent's page.
import type { ProtoAgent } from "../../../utils/prototypeOrg";

const props = defineProps<{ agents: ProtoAgent[] }>();
const emit = defineEmits<{ select: [id: string] }>();
const C = 460, R1 = 175, R2 = 330, RIN = 95, ROUT = 410;
const at = (r: number, deg: number) => ({ x: C + r * Math.cos(((deg - 90) * Math.PI) / 180), y: C + r * Math.sin(((deg - 90) * Math.PI) / 180) });

const layout = computed(() => {
  const top = props.agents.find((a) => a.reportsTo === null)!;
  const heads = props.agents.filter((a) => a.reportsTo === top.id);
  const team = (id: string) => props.agents.filter((a) => a.reportsTo === id);
  const leaves = heads.map((h) => Math.max(1, team(h.id).length));
  const unit = 360 / leaves.reduce((n, x) => n + x, 0);
  const nodes: { a: ProtoAgent; x: number; y: number; r: number; parent: { x: number; y: number } }[] = [{ a: top, ...at(0, 0), r: 46, parent: at(0, 0) }];
  const sectors: { id: string; tint: string; label: string; d: string; lx: number; ly: number }[] = [];
  let start = -unit * leaves[0]! / 2;
  heads.forEach((h, i) => {
    const span = unit * leaves[i]!, mid = start + span / 2;
    const hp = at(R1, mid);
    nodes.push({ a: h, ...hp, r: 38, parent: at(0, 0) });
    team(h.id).forEach((m, j) => nodes.push({ a: m, ...at(R2, start + unit * (j + 0.5)), r: 31, parent: hp }));
    const [a0, a1] = [start + 1.2, start + span - 1.2];
    const p = [at(ROUT, a0), at(ROUT, a1), at(RIN, a1), at(RIN, a0)];
    const large = span > 180 ? 1 : 0;
    const d = `M${p[0]!.x} ${p[0]!.y} A${ROUT} ${ROUT} 0 ${large} 1 ${p[1]!.x} ${p[1]!.y} L${p[2]!.x} ${p[2]!.y} A${RIN} ${RIN} 0 ${large} 0 ${p[3]!.x} ${p[3]!.y} Z`;
    const l = at(ROUT + 26, mid);
    const dept = agentProtoDepartment(h.department);
    sectors.push({ id: dept.id, tint: dept.tint, label: dept.label, d, lx: l.x, ly: l.y });
    start += span;
  });
  const pairs = nodes.flatMap((n) => n.a.alternatives.filter((o) => o > n.a.id).map((o) => [n, nodes.find((m) => m.a.id === o)!] as const)).filter(([, m]) => m);
  return { nodes, sectors, pairs };
});
// A dashed arc between two agents of a shared post: along their ring when they share one, else a curve through the space between.
const alt = (p: { x: number; y: number }, q: { x: number; y: number }) => {
  const rp = Math.hypot(p.x - C, p.y - C), rq = Math.hypot(q.x - C, q.y - C);
  const ap = Math.atan2(p.y - C, p.x - C), aq = Math.atan2(q.y - C, q.x - C);
  const sweep = ((aq - ap + 2 * Math.PI) % (2 * Math.PI)) < Math.PI ? 1 : 0;
  if (Math.abs(rp - rq) < 1) return `M${p.x} ${p.y} A${rp} ${rp} 0 0 ${sweep} ${q.x} ${q.y}`;
  return `M${p.x} ${p.y} Q${C + (p.x + q.x - 2 * C) * 0.9} ${C + (p.y + q.y - 2 * C) * 0.9} ${q.x} ${q.y}`;
};
const arc = (n: { a: ProtoAgent; r: number }) => {
  const share = Math.min(1, n.a.stats.active / 3), len = 2 * Math.PI * (n.r + 5);
  return { dash: `${share * len} ${len}`, len };
};
</script>

<template>
  <div class="org-c">
    <svg :viewBox="`0 0 ${2 * C} ${2 * C}`" class="org-c__svg" role="img" aria-label="L'organisation des agents, en anneaux">
      <defs>
        <clipPath v-for="n in layout.nodes" :id="`proto-clip-${n.a.id}`" :key="n.a.id"><circle :cx="n.x" :cy="n.y" :r="n.r" /></clipPath>
      </defs>
      <g v-for="s in layout.sectors" :key="s.id" :data-tint="s.tint" class="org-c__sector">
        <path :d="s.d" class="org-c__wedge" />
        <text :x="s.lx" :y="s.ly" class="org-c__dept" text-anchor="middle" dominant-baseline="middle">{{ s.label }}</text>
      </g>
      <circle :cx="C" :cy="C" :r="R1" class="org-c__orbit" /><circle :cx="C" :cy="C" :r="R2" class="org-c__orbit" />
      <path v-for="n in layout.nodes.slice(1)" :key="`l-${n.a.id}`" :d="`M${n.parent.x} ${n.parent.y} L${n.x} ${n.y}`" class="org-c__link" />
      <g v-for="[p, q] in layout.pairs" :key="`alt-${p.a.id}`">
        <path :d="alt(p, q)" class="org-c__alt" />
      </g>
      <g v-for="n in layout.nodes" :key="n.a.id" class="org-c__node" :data-tint="agentProtoDepartment(n.a.department).tint" role="link" tabindex="0"
         @click="emit('select', n.a.id)" @keydown.enter="emit('select', n.a.id)">
        <title>{{ n.a.name }} · {{ n.a.functions.join(", ") }}</title>
        <circle :cx="n.x" :cy="n.y" :r="n.r + 5" class="org-c__track" />
        <circle v-if="n.a.stats.active" :cx="n.x" :cy="n.y" :r="n.r + 5" class="org-c__active" :stroke-dasharray="arc(n).dash" :transform="`rotate(-90 ${n.x} ${n.y})`" />
        <image :href="n.a.face" :x="n.x - n.r" :y="n.y - n.r" :width="2 * n.r" :height="2 * n.r" :clip-path="`url(#proto-clip-${n.a.id})`" />
        <text :x="n.x" :y="n.y + n.r + 22" class="org-c__name" text-anchor="middle">{{ n.a.name }}</text>
        <text :x="n.x" :y="n.y + n.r + 38" class="org-c__fn" text-anchor="middle">{{ n.a.functions[0] }}</text>
      </g>
      <text :x="C" :y="C - 46 - 18" class="org-c__fn" text-anchor="middle">pour le Directeur</text>
    </svg>
    <p class="org-c__legend"><span class="org-c__key org-c__key--active" />affectations en cours (l'anneau plein : trois et plus) <span class="org-c__key org-c__key--alt" />en alternance</p>
  </div>
</template>
