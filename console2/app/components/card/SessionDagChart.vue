<script setup lang="ts">
// Le DAG de session d'une carte orchestrée (maquette validée, cartes-orchestrees.html) : les couloirs à gauche, le DAG en SVG défilant, le panneau
// du nœud choisi. Présentation seule : la géométrie vient de `layout`, le stade de `stepAt`, les textes de `stats` (utils/sessionDag.ts).
import type { AgentThreadView, CardDagView, DagNodeView } from "../../../contract-guildery/orchestrated";
import { H, LANE_W, LH, W, agentBudget, agentThreadTarget, layout, nextIndex, readable, stats, stepAt } from "~/utils/sessionDag";

// `thread` : le fil du sous-agent du nœud choisi, lu par le conteneur (SessionDag) ; le graphe lui dit le nœud choisi par `select`.
const props = defineProps<{ dag: CardDagView; thread?: AgentThreadView | null }>();
const emit = defineEmits<{ select: [node: DagNodeView | undefined] }>();
const D = L.card.dag;

const lay = computed(() => layout(props.dag));
const items = computed(() => stats(props.dag));
const byId = computed(() => new Map(lay.value.nodes.map((p) => [p.node.id, p])));

// Sélection initiale : le nœud en cours, sinon le dernier. Une relecture garde le nœud choisi tant qu'il existe.
const initial = () => (props.dag.nodes.find((n) => n.running) ?? props.dag.nodes.at(-1))?.id;
const sel = ref<string | undefined>(initial());
watch(() => props.dag, () => { if (!sel.value || !byId.value.has(sel.value)) sel.value = initial(); });
const cur = computed(() => (sel.value ? byId.value.get(sel.value) : undefined));
watch(() => cur.value?.node, (n) => emit("select", n), { immediate: true });
const near = computed(() => {
  const s = new Set<string>();
  if (!sel.value) return s;
  s.add(sel.value);
  for (const e of lay.value.edges) { if (e.from === sel.value) s.add(e.to); if (e.to === sel.value) s.add(e.from); }
  return s;
});
const stage = computed(() => (cur.value ? stepAt(props.dag.nodes, cur.value.i) : {}));
const stepId = computed(() => stage.value.step ?? "framing");

const showReturns = ref(true), showWaits = ref(true), showCaps = ref(true);
const scroller = ref<HTMLElement | null>(null);
const svg = ref<SVGSVGElement | null>(null);

// Amène le nœud au milieu du DAG défilant (sans animation à l'ouverture et pour qui préfère moins de mouvement).
function reveal(id: string, instant = false) {
  const p = byId.value.get(id), box = scroller.value;
  if (!p || !box) return;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  box.scrollTo({ left: Math.max(0, p.x - box.clientWidth / 2), behavior: instant || reduce ? "auto" : "smooth" });
}
function select(id: string) {
  sel.value = id;
  reveal(id);
}
onMounted(() => { if (sel.value) reveal(sel.value, true); });
function go(d: number) {
  const n = lay.value.nodes;
  if (!n.length) return;
  const i = cur.value ? nextIndex(cur.value.i, d, n.length) : 0;
  const id = n[i]!.node.id;
  select(id);
  svg.value?.querySelector<SVGGElement>(`[data-id="${CSS.escape(id)}"]`)?.focus({ preventScroll: true });
}
function onKey(e: KeyboardEvent, id: string) {
  if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(id); }
  else if (e.key === "ArrowRight") { e.preventDefault(); go(1); }
  else if (e.key === "ArrowLeft") { e.preventDefault(); go(-1); }
}

const laneClass: Record<string, string> = { director: "k-dir", orchestrator: "k-orch", po: "k-po", architect: "k-arch", planner: "k-plan", implementer: "k-impl", reviewer: "k-rev", prover: "k-proof", land: "k-land", other: "k-other" };
const nodeClass = (n: { lane: string; kind: string; digest?: true }) => [n.kind === "land-refused" ? "k-bad" : laneClass[n.lane], { digest: n.digest }];
const shortId = computed(() => props.dag.task.replace(/^\d{4}-\d{2}-\d{2}-/, ""));
const laneSub = (lane: string) => (lane === "orchestrator" ? `card-${shortId.value}` : D.sub[lane] ?? "");
const aria = (p: { node: { title: string; at: string; caption?: string } }) => `${p.node.title}, ${clock(p.node.at)}${p.node.caption ? `, ${p.node.caption}` : ""}`;
const meta = computed(() => {
  const n = cur.value?.node;
  if (!n) return [];
  const m = [clock(n.at)];
  if (n.endedAt) { const min = (Date.parse(n.endedAt) - Date.parse(n.at)) / 60_000; if (min >= 1) m.push(dur(min)); }
  if (n.running) m.push(D.live);
  if (n.model) m.push(n.model);
  if (n.calls) m.push(`${n.calls} ${D.toolsUnit}`);
  if (n.run) m.push(`run ${n.run}`);
  m.push(...agentBudget(n));
  return m;
});
// Brief, résumé rendu et retenu : un JSON s'affiche en champs libellés, tout autre texte tel quel.
const texts = computed(() => {
  const n = cur.value?.node;
  if (!n) return [];
  return ([["brief", n.brief], ["returned", n.returned], ["kept", n.kept]] as const)
    .filter((t): t is readonly ["brief" | "returned" | "kept", string] => !!t[1])
    .map(([id, text]) => ({ id, title: D.panel[id], text, fields: readable(text) }));
});
// Les noms de commits et de tests se lisent mieux en chasse fixe.
const monoKey = (key: string) => key === "commits" || key === "tests";
// Le fil d'un agent : défile dans sa boîte, qui reste en bas tant qu'il est en direct (une nouvelle étape se lit sans toucher à rien).
const wantsThread = computed(() => agentThreadTarget(cur.value?.node) !== undefined);
const threadBox = ref<HTMLElement | null>(null);
watch(() => [props.thread?.steps.length, props.thread?.live], async () => {
  if (!props.thread?.live) return;
  await nextTick();
  if (threadBox.value) threadBox.value.scrollTop = threadBox.value.scrollHeight;
}, { flush: "post" });
const toolMax = computed(() => Math.max(1, ...(cur.value?.node.tools ?? []).map((t) => t.n)));
</script>

<template>
  <div class="dag">
    <div class="statrow" role="group" :aria-label="L.card.tabs.dag">
      <div v-for="s in items" :key="s.key"><span>{{ D.stats[s.key] }}</span><b class="num">{{ s.value }}</b></div>
      <div class="stage-pill"><span class="pill" :style="{ background: stepTint(stepId) }">{{ D.stage }} : {{ D.steps[stepId] ?? stepId }}<template v-if="stage.phase"> · {{ D.phase }} : {{ stage.phase }}</template></span></div>
    </div>
    <p v-if="dag.partial" class="partial" role="status">{{ D.partial }}</p>
    <div class="tools">
      <label><input v-model="showReturns" type="checkbox"> {{ D.toggles.returns }}</label>
      <label><input v-model="showWaits" type="checkbox"> {{ D.toggles.waits }}</label>
      <label><input v-model="showCaps" type="checkbox"> {{ D.toggles.captions }}</label>
      <span class="sp" />
      <button class="btn" type="button" :aria-label="D.prevAria" @click="go(-1)">{{ D.prev }}</button>
      <button class="btn" type="button" :aria-label="D.nextAria" @click="go(1)">{{ D.next }}</button>
    </div>
    <div class="stage">
      <div class="dagwrap">
        <svg class="lanes" :width="LANE_W" :height="lay.height" :viewBox="`0 0 ${LANE_W} ${lay.height}`" aria-hidden="true">
          <g v-for="(l, r) in lay.lanes" :key="l.lane">
            <rect x="0" :y="l.y" :width="LANE_W" :height="LH" class="lane-bg" :class="{ alt: r % 2 }" />
            <text x="8" :y="l.y + LH / 2 - 4">{{ D.lanes[l.lane] }}</text>
            <text x="8" :y="l.y + LH / 2 + 11" class="s">{{ laneSub(l.lane) }}</text>
          </g>
        </svg>
        <div ref="scroller" class="dagscroll">
          <svg
            ref="svg" role="group" :aria-label="D.graphAria" :width="lay.width" :height="lay.height" :viewBox="`0 0 ${lay.width} ${lay.height}`"
            :class="{ 'hide-return': !showReturns, 'hide-wait': !showWaits, 'hide-cap': !showCaps }"
          >
            <defs>
              <marker v-for="m in ['a', 'g', 'h', 'l']" :id="`dag-m-${m}`" :key="m" :class="`m-${m}`" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" /></marker>
            </defs>
            <rect v-for="(l, r) in lay.lanes" :key="l.lane" x="0" :y="l.y" :width="lay.width" :height="LH" class="lane-bg" :class="{ alt: r % 2 }" />
            <g class="runband">
              <g v-for="r in lay.runs" :key="r.n">
                <rect :x="r.x1" y="8" :width="r.x2 - r.x1" height="20" rx="3" />
                <text :x="r.x1 + 7" y="22">{{ r.label }}</text>
              </g>
            </g>
            <line v-for="x in lay.resumes" :key="x" :x1="x" :x2="x" y1="30" :y2="lay.height - 4" class="resume" />
            <g class="wait">
              <g v-for="w in lay.waits" :key="w.id">
                <rect :x="w.x1" :y="w.y - 9" :width="w.x2 - w.x1" height="18" rx="2" />
                <text :x="w.x1 + (w.x2 - w.x1) / 2" :y="w.y + 4" text-anchor="middle">{{ w.label }}</text>
              </g>
            </g>
            <path
              v-for="e in lay.edges" :key="`${e.from}>${e.to}`" :d="e.d" class="edge" :class="[e.kind, { dim: !!sel && e.from !== sel && e.to !== sel }]"
              :marker-end="`url(#dag-m-${e.marker})`"
            />
            <g
              v-for="p in lay.nodes" :key="p.node.id" :data-id="p.node.id" class="node" :class="[nodeClass(p.node), { sel: p.node.id === sel, dim: !!sel && !near.has(p.node.id) }]"
              tabindex="0" role="button" :aria-label="aria(p)" :aria-pressed="p.node.id === sel" @click="select(p.node.id)" @keydown="onKey($event, p.node.id)"
            >
              <rect :x="p.x - W / 2" :y="p.y - H / 2" :width="W" :height="H" rx="4" />
              <text :x="p.x" :y="p.y" class="n">{{ p.node.label }}</text>
              <text :x="p.x" :y="p.y + H / 2 + 12" class="c">{{ p.node.caption ?? "" }}</text>
            </g>
          </svg>
        </div>
      </div>
      <aside class="side" aria-live="polite">
        <template v-if="cur">
          <div class="sample">{{ D.kinds[cur.node.kind] }}<template v-if="cur.node.digest"> · {{ D.digest }}</template></div>
          <h3>{{ cur.node.title }}</h3>
          <div class="meta"><span v-for="m in meta" :key="m">{{ m }}</span></div>
          <template v-for="t in texts" :key="t.id">
            <h4>{{ t.title }}</h4>
            <div class="box" :class="{ kept: t.id === 'kept' }">
              <dl v-if="t.fields" class="fields">
                <template v-for="f in t.fields" :key="f.key">
                  <dt>{{ D.panel.fields[f.key] ?? f.key }}</dt>
                  <dd v-if="f.kind === 'text'" :class="{ mono: monoKey(f.key) }">{{ f.text }}</dd>
                  <dd v-else-if="f.kind === 'list'" :class="{ mono: monoKey(f.key) }"><ul><li v-for="(it, i) in f.items" :key="i">{{ it }}</li></ul></dd>
                  <dd v-else><dl class="pairs"><template v-for="[k, v] in f.pairs" :key="k"><dt>{{ k }}</dt><dd :class="{ mono: monoKey(f.key) }">{{ v }}</dd></template></dl></dd>
                </template>
              </dl>
              <template v-else>{{ t.text }}</template>
            </div>
          </template>
          <template v-if="cur.node.note"><h4>{{ D.panel.note }}</h4><div class="box">{{ cur.node.note }}</div></template>
          <template v-if="cur.node.command"><h4>{{ D.panel.command }}</h4><div class="box mono">{{ cur.node.command }}</div></template>
          <template v-if="cur.node.tools?.length">
            <h4>{{ D.panel.tools }}</h4>
            <div class="bars"><div v-for="t in cur.node.tools" :key="t.name"><span>{{ t.name }}</span><i :style="{ width: `${Math.round((t.n / toolMax) * 100)}%` }" /><b class="num">{{ t.n }}</b></div></div>
          </template>
          <template v-if="wantsThread">
            <h4>{{ D.panel.thread }}<small v-if="thread?.live" class="live"> · {{ D.panel.threadLive }}</small></h4>
            <p v-if="thread && !thread.steps.length" class="threadempty">{{ D.panel.threadEmpty }}</p>
            <ol v-else-if="thread" ref="threadBox" class="thread" :aria-label="D.panel.thread">
              <li v-for="(s, i) in thread.steps" :key="i"><span class="at">{{ clock(s.at) }}</span><span class="kd">{{ s.kind }}</span><span class="tx">{{ s.text }}</span></li>
            </ol>
          </template>
          <template v-if="cur.node.transcript"><h4>{{ D.panel.transcript }}</h4><div class="box mono">{{ cur.node.transcript }}</div></template>
          <div class="navbtns">
            <button class="btn" type="button" :aria-label="D.prevAria" @click="go(-1)">◀</button>
            <button class="btn" type="button" :aria-label="D.nextAria" @click="go(1)">▶</button>
          </div>
        </template>
      </aside>
    </div>
  </div>
</template>

<style scoped>
/* Les couleurs de couloir : des mélanges des jetons du skin, donc justes en clair comme en sombre. Fond = la ligne diluée dans le papier. */
.dag {
  --ln-orch: var(--sk-accent); --ln-plan: var(--sk-info); --ln-impl: var(--sk-ink3); --ln-proof: var(--sk-ok); --ln-dir: var(--sk-human); --ln-land: var(--sk-ink2);
  --ln-po: color-mix(in oklab, var(--st-framing) 35%, var(--sk-warn) 65%);
  --ln-arch: color-mix(in oklab, var(--sk-bad) 60%, var(--sk-info) 40%);
  --ln-rev: color-mix(in oklab, color-mix(in oklab, var(--st-review) 25%, var(--sk-info)) 60%, var(--sk-bad));
  --bg-of: 16%;
  container-type: inline-size;
  background: var(--sk-surface); border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); overflow: hidden; min-width: 0;
}
.statrow { display: flex; flex-wrap: wrap; gap: 6px 22px; padding: 10px 14px; border-bottom: 1px solid var(--sk-line); font-size: 13px; background: var(--sk-raised); }
.statrow div { display: flex; gap: 6px; align-items: baseline; }
.statrow span { color: var(--sk-ink3); font-size: 11.5px; text-transform: uppercase; letter-spacing: .05em; }
.statrow b { font-family: var(--sk-font-mono); font-weight: 500; }
.stage-pill { margin-left: auto; }
.pill { font-size: 11.5px; font-weight: 600; border-radius: 3px; padding: 2px 8px; color: var(--sk-ink); border: 1px solid var(--sk-line2); }
.partial { margin: 0; padding: 6px 14px; font-size: 12.5px; color: var(--sk-warn); border-bottom: 1px solid var(--sk-line); }
.tools { display: flex; flex-wrap: wrap; gap: 6px 18px; align-items: center; padding: 8px 14px; border-bottom: 1px solid var(--sk-line); font-size: 13px; color: var(--sk-ink2); }
.tools label { display: inline-flex; gap: 6px; align-items: center; cursor: pointer; }
.tools input { accent-color: var(--sk-accent); }
.tools .sp { flex: 1; }
.btn { font: inherit; font-size: 13px; background: var(--sk-raised); color: var(--sk-ink); border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); padding: 3px 10px; cursor: pointer; }
.btn:hover, .btn:focus-visible { border-color: var(--sk-accent); outline: none; }
.btn:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 1px; }
.stage { display: grid; grid-template-columns: minmax(0, 1fr) 340px; }
@container (max-width: 760px) { .stage { grid-template-columns: minmax(0, 1fr); } .side { border-left: 0 !important; border-top: 1px solid var(--sk-line); } }
.dagwrap { display: grid; grid-template-columns: 112px minmax(0, 1fr); min-width: 0; }
.dagscroll { overflow-x: auto; min-width: 0; padding-bottom: 6px; }
.lanes text { font-size: 12px; font-weight: 600; fill: var(--sk-ink); }
.lanes text.s { font: 10px var(--sk-font-mono); fill: var(--sk-ink3); font-weight: 400; }
.lane-bg { fill: none; stroke: var(--sk-line); stroke-width: 1; }
.lane-bg.alt { fill: var(--sk-sunk); fill-opacity: .35; stroke: none; }
.runband rect { fill: color-mix(in oklab, var(--ln-orch) 16%, var(--sk-raised)); stroke: var(--ln-orch); stroke-width: 1; }
.runband text { font: 500 10.5px var(--sk-font-mono); fill: var(--sk-ink); }
.resume { stroke: var(--ln-orch); stroke-dasharray: 3 4; stroke-width: 1; opacity: .7; }
.wait rect { fill: var(--sk-human-bg); stroke: var(--sk-human); stroke-width: 1; stroke-dasharray: 3 3; }
.wait text { font: 500 10.5px var(--sk-font-mono); fill: var(--sk-ink); }
.node { cursor: pointer; outline: none; }
.node rect { fill: var(--nf); stroke: var(--ns); stroke-width: 1.4; }
.node text.n { font-size: 11px; font-weight: 600; text-anchor: middle; dominant-baseline: central; fill: var(--sk-ink); }
.node text.c { font-size: 9.5px; text-anchor: middle; fill: var(--sk-ink2); }
.node:focus-visible rect, .node.sel rect { stroke-width: 3; }
.node.sel rect { filter: drop-shadow(0 0 4px var(--ns)); }
.node.digest rect { stroke-dasharray: 4 3; }
.k-orch { --ns: var(--ln-orch); --nf: color-mix(in oklab, var(--ln-orch) 16%, var(--sk-raised)); }
.k-plan { --ns: var(--ln-plan); --nf: color-mix(in oklab, var(--ln-plan) 16%, var(--sk-raised)); }
.k-impl { --ns: var(--ln-impl); --nf: color-mix(in oklab, var(--ln-impl) 16%, var(--sk-raised)); }
.k-rev { --ns: var(--ln-rev); --nf: color-mix(in oklab, var(--ln-rev) 16%, var(--sk-raised)); }
.k-proof { --ns: var(--ln-proof); --nf: color-mix(in oklab, var(--ln-proof) 16%, var(--sk-raised)); }
.k-dir { --ns: var(--ln-dir); --nf: var(--sk-human-bg); }
.k-land, .k-other { --ns: var(--ln-land); --nf: color-mix(in oklab, var(--ln-land) 14%, var(--sk-raised)); }
.k-po { --ns: var(--ln-po); --nf: color-mix(in oklab, var(--ln-po) 16%, var(--sk-raised)); }
.k-arch { --ns: var(--ln-arch); --nf: color-mix(in oklab, var(--ln-arch) 16%, var(--sk-raised)); }
.k-bad { --ns: var(--sk-bad); --nf: color-mix(in oklab, var(--sk-bad) 16%, var(--sk-raised)); }
.edge { fill: none; stroke-width: 1.5; }
.edge.dispatch { stroke: var(--sk-accent); stroke-width: 2; }
.edge.return { stroke: var(--sk-ink2); stroke-dasharray: 5 4; }
.edge.human { stroke: var(--sk-human); stroke-dasharray: 2 3; }
.edge.flow { stroke: var(--sk-line2); }
.m-a path { fill: var(--sk-accent); } .m-g path { fill: var(--sk-ink2); } .m-h path { fill: var(--sk-human); } .m-l path { fill: var(--sk-line2); }
.edge.dim, .node.dim { opacity: .28; }
.hide-return .edge.return, .hide-wait .wait { display: none; }
.hide-cap .node text.c { display: none; }
.side { border-left: 1px solid var(--sk-line); padding: 14px 16px; background: var(--sk-raised); min-width: 0; font-size: 13.5px; }
.side h3 { font-size: 16px; margin: 4px 0 2px; color: var(--sk-ink); }
.side .meta { display: flex; flex-wrap: wrap; gap: 4px 12px; font-family: var(--sk-font-mono); font-size: 11.5px; color: var(--sk-ink3); margin: 2px 0 10px; }
.side h4 { margin: 12px 0 4px; font-size: 11.5px; text-transform: uppercase; letter-spacing: .06em; color: var(--sk-ink3); }
.side .box { background: var(--sk-sunk); border-radius: var(--sk-radius); padding: 8px 10px; font-size: 13px; white-space: pre-wrap; overflow-wrap: anywhere; color: var(--sk-ink); }
.side .box.mono { font-family: var(--sk-font-mono); font-size: 12px; }
.side .box.kept { background: var(--st-delivered); border-left: 3px solid var(--sk-ok); }
.side .box:has(.fields) { white-space: normal; }
.fields, .fields dd, .fields ul { margin: 0; }
.fields dt { margin: 8px 0 2px; font-size: 11.5px; text-transform: uppercase; letter-spacing: .06em; color: var(--sk-ink3); overflow-wrap: anywhere; }
.fields dt:first-child { margin-top: 0; }
.fields dd { white-space: pre-wrap; overflow-wrap: anywhere; }
.fields ul { padding-left: 16px; }
.fields li { overflow-wrap: anywhere; }
.fields .mono { font-family: var(--sk-font-mono); font-size: 12px; }
.fields .pairs { margin: 0 0 0 4px; padding-left: 8px; border-left: 2px solid var(--sk-line2); }
.fields .pairs dt { margin: 4px 0 0; font-family: var(--sk-font-mono); font-size: 11px; text-transform: none; letter-spacing: 0; }
.side h4 .live { text-transform: none; letter-spacing: 0; font-weight: 400; }
.threadempty { margin: 0; font-size: 12.5px; color: var(--sk-ink3); }
.thread { list-style: none; margin: 0; padding: 6px 8px; max-height: 240px; overflow-y: auto; background: var(--sk-sunk); border-radius: var(--sk-radius); font-family: var(--sk-font-mono); font-size: 11.5px; }
.thread li { display: grid; grid-template-columns: auto 44px minmax(0, 1fr); gap: 0 8px; padding: 1px 0; }
.thread .at, .thread .kd { color: var(--sk-ink3); }
.thread .tx { white-space: pre-wrap; overflow-wrap: anywhere; color: var(--sk-ink); }
.bars { display: grid; gap: 3px; }
.bars div { display: grid; grid-template-columns: 62px 1fr 26px; gap: 6px; align-items: center; font-family: var(--sk-font-mono); font-size: 11.5px; color: var(--sk-ink2); }
.bars i { display: block; height: 8px; background: var(--sk-accent); border-radius: 1px; opacity: .75; }
.navbtns { display: flex; gap: 6px; margin-top: 12px; }
.sample { font-size: 12px; color: var(--sk-warn); font-weight: 600; letter-spacing: .04em; text-transform: uppercase; }
@media (prefers-reduced-motion: no-preference) { .node, .edge { transition: opacity .15s; } }
</style>
