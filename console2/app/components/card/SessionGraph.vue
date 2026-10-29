<script setup lang="ts">
// Graphe des sessions d'une tâche, lu de haut en bas comme un diagramme de séquence : l'orchestrateur en
// tête avec sa ligne de vie, les sessions dans l'ordre du temps (passé en haut, planifié en bas).
// Le contenu des messages (envoyé / renvoyé) n'apparaît qu'au survol ou au focus ; le clic ouvre l'inspecteur.
import type { CardDetail, GraphEdge, GraphNode, StepId } from "~/data/types";

const props = defineProps<{ detail: CardDetail; focus: StepId | null }>();

const W = 780, LX = 390, NW = 168, NH = 92, HW = 220, HH = 92, ARROW = 96, GAP = 36, PAD = 14, INDENT = 28, L = 5;

const showPlanned = ref(true);
const sel = ref<{ kind: "node" | "edge"; id: string } | null>(null);
const root = ref<HTMLElement | null>(null);
const stage = ref<HTMLElement | null>(null);

// Les itérations d'une même étape sont déjà regroupées (nœud-groupe) : le graphe n'en déplie que ce qu'on lui demande, avec une borne d'affichage.
const LIMIT = 40;
const expanded = ref<Set<string>>(new Set());
const olderShown = ref<Set<string>>(new Set());
const flip = (r: Ref<Set<string>>, id: string) => { const n = new Set(r.value); if (n.has(id)) n.delete(id); else n.add(id); r.value = n; };
const toggleGroup = (id: string) => flip(expanded, id);
const toggleOlder = (id: string) => flip(olderShown, id);
const nodesBase = computed(() => props.detail.graph.nodes);
const groups = computed(() => nodesBase.value.filter((n) => n.members));
const shownMembers = (g: GraphNode) => (olderShown.value.has(g.id) ? g.members! : g.members!.slice(-LIMIT));
const nodesAll = computed(() => nodesBase.value.flatMap((n) => (n.members && expanded.value.has(n.id) ? shownMembers(n) : [n])));
const edgesAll = computed<GraphEdge[]>(() => {
  const open = new Set(groups.value.filter((g) => expanded.value.has(g.id)).map((g) => g.id));
  const shown = new Set(nodesAll.value.map((n) => n.id));
  return [
    ...props.detail.graph.edges.filter((e) => !open.has(e.to)),
    ...groups.value.filter((g) => open.has(g.id)).flatMap((g) => g.memberEdges!.filter((e) => shown.has(e.to))),
  ];
});
// Tout nœud connu, groupes et membres compris (libellés, inspecteur).
const everyNode = computed(() => [...nodesBase.value, ...groups.value.flatMap((g) => g.members!)]);
const everyEdge = computed(() => [...props.detail.graph.edges, ...groups.value.flatMap((g) => g.memberEdges!)]);
const hub = computed(() => nodesAll.value.find((n) => n.role === "orchestrator") ?? [...nodesAll.value].sort((a, b) => a.col - b.col)[0] ?? null);

type Placed = GraphNode & { x: number; y: number; w: number; h: number; side: "l" | "r" | "c"; parent: string | null; depth: number };

const layout = computed(() => {
  const h = hub.value;
  if (!h) return { placed: [] as Placed[], rows: [] as { y: number; step: StepId; show: boolean }[], height: 0 };
  const rest = nodesAll.value.filter((n) => n.id !== h.id && (showPlanned.value || n.state !== "planned"));
  const edges = edgesAll.value;
  const idx = new Map(nodesAll.value.map((n, i) => [n.id, i]));
  const cmp = (a: GraphNode, b: GraphNode) => a.col - b.col || idx.get(a.id)! - idx.get(b.id)!;
  const ids = new Set(rest.map((n) => n.id));
  const par = (n: GraphNode) => { const p = edges.find((e) => e.to === n.id)?.from ?? h.id; return p === h.id || ids.has(p) ? p : h.id; };
  const kids = (id: string) => rest.filter((n) => par(n) === id).sort(cmp);

  const placed: Placed[] = [{ ...h, x: LX - HW / 2, y: PAD, w: HW, h: HH, side: "c", parent: null, depth: 0 }];
  const rows: { y: number; step: StepId; show: boolean }[] = [];
  const top = PAD + HH + 40;
  let y = top;
  const done = new Set<string>();
  const pushRow = (items: { n: GraphNode; side: "l" | "r"; depth: number; x: number }[]) => {
    const prev = rows[rows.length - 1];
    rows.push({ y, step: items[0]!.n.step, show: !prev || prev.step !== items[0]!.n.step });
    items.forEach((it) => { done.add(it.n.id); placed.push({ ...it.n, x: it.x, y, w: NW, h: NH, side: it.side, parent: par(it.n), depth: it.depth }); });
    y += NH + GAP;
  };
  const rightX = LX + ARROW, leftX = LX - ARROW - NW;
  const chain = (n: GraphNode, side: "l" | "r", depth: number) => {
    kids(n.id).forEach((c) => {
      pushRow([{ n: c, side, depth, x: (side === "r" ? rightX + INDENT * depth : leftX - INDENT * depth) }]);
      chain(c, side, depth + 1);
    });
  };
  const roots = kids(h.id);
  // deux sessions de même colonne sont parallèles : même ligne, une de chaque côté
  for (let i = 0; i < roots.length; ) {
    const grp = roots.filter((r) => r.col === roots[i]!.col).slice(0, 2);
    const first = roots.slice(i).filter((r) => r.col === roots[i]!.col).slice(0, 2);
    const g = first.length ? first : grp;
    pushRow(g.map((n, k) => ({ n, side: k === 0 ? "r" as const : "l" as const, depth: 0, x: k === 0 ? rightX : leftX })));
    g.forEach((n, k) => chain(n, k === 0 ? "r" : "l", 1));
    i += g.length;
  }
  // sécurité : orphelins ou cycles
  rest.filter((n) => !done.has(n.id)).forEach((n) => pushRow([{ n, side: "r", depth: 0, x: rightX }]));
  const height = rows.length ? y - GAP + PAD : top;
  return { placed, rows, height };
});

const pos = computed(() => new Map(layout.value.placed.map((n) => [n.id, n])));
const hasKids = computed(() => layout.value.placed.length > 1);
const visEdges = computed(() => edgesAll.value.filter((e) => pos.value.has(e.from) && pos.value.has(e.to) && (showPlanned.value || !e.planned)));

const txt = (m?: { summary?: string; payload?: string }) => (m?.summary || m?.payload?.replace(/\s+/g, " ").trim() || "");

const edgeGeo = computed(() => visEdges.value.map((e) => {
  const a = pos.value.get(e.from)!, b = pos.value.get(e.to)!;
  if (a.side === "c") {
    const right = b.side === "r", cy = b.y + NH / 2, t = right ? -2 : 2;
    const x2 = right ? b.x : b.x + NW, mx = (LX + x2) / 2;
    return { e, sent: `M${LX},${cy - L} L${x2 + t},${cy - L}`, back: `M${x2 + t},${cy + L} L${LX},${cy + L}`, hit: `M${LX},${cy} L${x2},${cy}`, dots: [[LX, cy - L], [LX, cy + L]], icons: [[mx - 6, cy - L - 16], [mx - 6, cy + L + 4]], cx: mx, cy };
  }
  const x0 = Math.max(a.x, b.x), xs = x0 + 22, xr = x0 + 36, y1 = a.y + NH, y2 = b.y - 2, my = (y1 + y2) / 2;
  return { e, sent: `M${xs},${y1} L${xs},${y2}`, back: `M${xr},${y2} L${xr},${y1}`, hit: `M${(xs + xr) / 2},${y1} L${(xs + xr) / 2},${y2}`, dots: [], icons: [[xs - 17, my - 6], [xr + 6, my - 6]], cx: (xs + xr) / 2, cy: my };
}));

const dim = (n: GraphNode) => props.focus !== null && n.step !== props.focus && n.role !== "orchestrator";
const edgeDim = (e: GraphEdge) => props.focus !== null && pos.value.get(e.to)?.step !== props.focus;

// ─── infobulle (survol / focus) ───────────────────────────────────────────────────────────────
const tip = ref<{ e: GraphEdge; x: number; y: number } | null>(null);
const TW = 300, TH = 150;
const place = (cx: number, cy: number) => {
  const r = stage.value?.getBoundingClientRect();
  if (!r) return { x: 8, y: 8 };
  const px = cx - r.left, py = cy - r.top;
  const x = Math.max(8, Math.min(px + 14, r.width - TW - 8));
  const y = py + 18 + TH > r.height ? Math.max(8, py - TH - 10) : py + 18;
  return { x, y };
};
const edgeInto = (id: string) => edgesAll.value.find((e) => e.to === id && pos.value.has(e.from));
const showTip = (e: GraphEdge | undefined, ev: PointerEvent | FocusEvent) => {
  if (!e) return;
  if ("clientX" in ev) tip.value = { e, ...place(ev.clientX, ev.clientY) };
  else { const r = (ev.currentTarget as Element).getBoundingClientRect(); tip.value = { e, ...place(r.left + r.width / 2, r.top + r.height / 2) }; }
};
const moveTip = (ev: PointerEvent) => { if (tip.value) tip.value = { ...tip.value, ...place(ev.clientX, ev.clientY) }; };
const hideTip = () => { tip.value = null; };
const tipFrom = computed(() => (tip.value ? nodeLabelOf(tip.value.e.from) : ""));

// ─── sélection et clavier ─────────────────────────────────────────────────────────────────────
const order = computed(() => [...layout.value.placed].sort((a, b) => a.y - b.y || a.x - b.x));
const selectNode = (id: string) => {
  // Un groupe se déplie (ou se replie) au clic ou à Entrée, et s'inspecte : l'inspecteur liste ses sessions.
  if (nodesBase.value.some((n) => n.id === id && n.members)) { flip(expanded, id); hideTip(); sel.value = { kind: "node", id }; return; }
  sel.value = sel.value?.kind === "node" && sel.value.id === id ? null : { kind: "node", id }; };
const selectEdge = (id: string) => { sel.value = sel.value?.kind === "edge" && sel.value.id === id ? null : { kind: "edge", id }; };
const focusNode = (id: string) => nextTick(() => root.value?.querySelector<SVGGElement>(`[data-node="${id}"]`)?.focus());
const onNodeKey = (ev: KeyboardEvent, n: Placed) => {
  if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); selectNode(n.id); return; }
  const dirn = ev.key === "ArrowDown" || ev.key === "ArrowRight" ? 1 : ev.key === "ArrowUp" || ev.key === "ArrowLeft" ? -1 : 0;
  if (!dirn) return;
  ev.preventDefault();
  const i = order.value.findIndex((o) => o.id === n.id);
  const t = order.value[i + dirn];
  if (t) focusNode(t.id);
};
const onEdgeKey = (ev: KeyboardEvent, id: string) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); selectEdge(id); } else if (ev.key === "Escape") hideTip(); };

watch(showPlanned, () => { hideTip(); if (sel.value && !(sel.value.kind === "node" ? everyNode.value.some((n) => n.id === sel.value!.id) : visEdges.value.some((e) => e.id === sel.value!.id))) sel.value = null; });

// ─── présentation des états ───────────────────────────────────────────────────────────────────
const STATE: Record<string, { icon: string; text: string; cls: string }> = {
  running: { icon: "i-lucide-loader-circle", text: "En cours", cls: "run" },
  "waiting-human": { icon: "i-lucide-hand", text: "Attend l'humain", cls: "human" },
  done: { icon: "i-lucide-circle-check", text: "Terminée", cls: "ok" },
  failed: { icon: "i-lucide-circle-x", text: "Échec", cls: "bad" },
  queued: { icon: "i-lucide-clock", text: "En file", cls: "wait" },
  planned: { icon: "i-lucide-circle-dashed", text: "Planifiée", cls: "plan" },
};
const legend = ["running", "waiting-human", "done", "failed", "queued", "planned"];

const nodeTokens = (n: GraphNode) => (n.tokens ? n.tokens.in + n.tokens.out : null);
const nodeDuration = (n: GraphNode) => (n.durationMin ?? (n.state === "planned" ? undefined : n.startedMin));
function nodeLabelOf(id: string) { return everyNode.value.find((n) => n.id === id)?.label ?? id; }

const selNode = computed(() => (sel.value?.kind === "node" ? everyNode.value.find((n) => n.id === sel.value!.id) ?? null : null));
const selEdge = computed(() => (sel.value?.kind === "edge" ? everyEdge.value.find((e) => e.id === sel.value!.id) ?? null : null));
const inEdges = computed(() => (selNode.value ? visEdges.value.filter((e) => e.to === selNode.value!.id) : []));
const outEdges = computed(() => (selNode.value ? visEdges.value.filter((e) => e.from === selNode.value!.id) : []));
const edgeAria = (e: GraphEdge) => `Délégation de ${nodeLabelOf(e.from)} vers ${nodeLabelOf(e.to)}. Envoyé : ${txt(e.sent)}.${e.planned ? " Planifiée." : e.returned ? ` Renvoyé : ${txt(e.returned)}.` : " Retour attendu."}`;
const nodeAria = (n: GraphNode) => (n.members ? `${n.label} : ${n.members.length} sessions, ${STATE[n.state]!.text}, ${expanded.value.has(n.id) ? "déplié" : "replié"}. Entrée pour ${expanded.value.has(n.id) ? "replier" : "déplier"}.` : `${n.label}, ${n.agent}, ${STATE[n.state]!.text}`);
const tipGroup = computed(() => nodesBase.value.find((n) => n.id === tip.value?.e.to && n.members));
const sessionState = (st: string) => STATE[st]?.text ?? st;
</script>

<template>
  <section ref="root" class="sg" aria-label="Graphe des sessions">
    <div class="bar">
      <ul class="legend" aria-label="Légende des états">
        <li v-for="s in legend" :key="s" :class="STATE[s]!.cls"><UIcon :name="STATE[s]!.icon" :class="{ spin: s === 'running' }" /> {{ STATE[s]!.text }}</li>
      </ul>
      <label class="toggle"><USwitch v-model="showPlanned" size="sm" /> Afficher le planifié</label>
    </div>

    <ul v-if="groups.length" class="groups" aria-label="Itérations regroupées">
      <li v-for="g in groups" :key="g.id">
        <span class="gname"><b>{{ g.label }}</b> <span class="muted">{{ g.members!.length }} sessions regroupées</span></span>
        <UButton size="xs" color="neutral" variant="outline" :icon="expanded.has(g.id) ? 'i-lucide-chevrons-down-up' : 'i-lucide-chevrons-up-down'" :aria-expanded="expanded.has(g.id)" @click="toggleGroup(g.id)">{{ expanded.has(g.id) ? "Replier" : `Déplier (${Math.min(LIMIT, g.members!.length)} plus récentes)` }}</UButton>
        <UButton v-if="expanded.has(g.id) && g.members!.length > LIMIT" size="xs" color="neutral" variant="ghost" @click="toggleOlder(g.id)">{{ olderShown.has(g.id) ? `Masquer les ${g.members!.length - LIMIT} plus anciens` : `Afficher les ${g.members!.length - LIMIT} plus anciens` }}</UButton>
      </li>
    </ul>

    <p v-if="!hub" class="empty">Aucune session pour cette tâche pour l'instant.</p>
    <template v-else>
      <p v-if="!hasKids" class="empty">Aucune session déléguée pour l'instant : l'orchestrateur n'a rien envoyé.</p>
      <div ref="stage" class="stage" @pointerleave="hideTip">
        <div class="scroll" :data-tall="layout.height > 700 || undefined">
          <svg :viewBox="`0 0 ${W} ${layout.height}`" :style="{ width: '100%', maxWidth: W + 'px', minWidth: Math.round(W * 0.9) + 'px' }" role="group" aria-label="Sessions et délégations">
            <defs>
              <marker id="sg-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="8" markerHeight="8" orient="auto"><path d="M1,1 L7,4 L1,7" class="arrow" /></marker>
              <marker id="sg-arrow-back" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M1,1 L7,4 L1,7" class="arrow back" /></marker>
            </defs>

            <line v-if="hasKids" :x1="LX" :y1="PAD + HH" :x2="LX" :y2="layout.height - PAD" class="life" />

            <g v-for="(r, i) in layout.rows" :key="i">
              <g v-if="r.show" class="stepmark">
                <circle :cx="PAD + 5" :cy="r.y + 11" r="5" class="sdot" :style="{ fill: `color-mix(in oklab, ${stepTint(r.step)} 45%, var(--sk-ink))` }" />
                <text :x="PAD + 16" :y="r.y + 15" class="stext2">{{ stepLabel(r.step) }}</text>
              </g>
            </g>

            <g v-for="g in edgeGeo" :key="g.e.id" class="edge" :class="{ planned: g.e.planned, sel: sel?.kind === 'edge' && sel.id === g.e.id, dim: edgeDim(g.e) }" role="button" tabindex="0" :aria-label="edgeAria(g.e)" :aria-pressed="sel?.kind === 'edge' && sel.id === g.e.id" @click="selectEdge(g.e.id)" @keydown="onEdgeKey($event, g.e.id)" @pointerenter="showTip(g.e, $event)" @pointermove="moveTip" @pointerleave="hideTip" @focus="showTip(g.e, $event)" @blur="hideTip">
              <path :d="g.hit" class="hit" />
              <path :d="g.sent" class="sent" pathLength="1" marker-end="url(#sg-arrow)" />
              <path :d="g.back" class="back" :class="{ missing: !g.e.returned || g.e.planned }" marker-end="url(#sg-arrow-back)" />
              <circle v-for="(d, k) in g.dots" :key="k" :cx="d[0]" :cy="d[1]" r="3" class="dot" />
              <foreignObject :x="g.icons[0]![0]" :y="g.icons[0]![1]" width="12" height="12" class="ifo"><UIcon name="i-lucide-arrow-up-right" class="mi" /></foreignObject>
              <foreignObject v-if="!g.e.planned" :x="g.icons[1]![0]" :y="g.icons[1]![1]" width="12" height="12" class="ifo"><UIcon name="i-lucide-arrow-down-left" class="mi" :class="{ ghost: !g.e.returned }" /></foreignObject>
            </g>

            <g v-for="n in layout.placed" :key="n.id" class="node" :class="[STATE[n.state]!.cls, { ghost: n.state === 'planned', hub: n.side === 'c', sel: sel?.kind === 'node' && sel.id === n.id, dim: dim(n) }]" :data-node="n.id" role="button" tabindex="0" :aria-label="nodeAria(n)" :aria-pressed="n.members ? undefined : sel?.kind === 'node' && sel.id === n.id" :aria-expanded="n.members ? expanded.has(n.id) : undefined" :transform="`translate(${n.x},${n.y})`" @click="selectNode(n.id)" @keydown="onNodeKey($event, n)" @pointerenter="showTip(edgeInto(n.id), $event)" @pointermove="moveTip" @pointerleave="hideTip" @focus="showTip(edgeInto(n.id), $event)" @blur="hideTip">
              <template v-if="n.members"><rect :x="8" :y="8" :width="n.w" :height="n.h" :rx="6" class="box stack" /><rect :x="4" :y="4" :width="n.w" :height="n.h" :rx="6" class="box stack" /></template>
              <rect :width="n.w" :height="n.h" :rx="6" class="box" />
              <foreignObject :width="n.w" :height="n.h" class="fo">
                <div class="ncontent">
                  <div class="l1"><UIcon :name="STATE[n.state]!.icon" class="si" :class="{ spin: n.state === 'running' }" /><span class="nlabel">{{ n.label }}</span></div>
                  <div class="mono agent">{{ n.agent }}</div>
                  <div class="l3"><span class="stext">{{ STATE[n.state]!.text }}</span><UIcon v-if="n.members" name="i-lucide-chevrons-up-down" class="chev" aria-hidden="true" /></div>
                  <div class="l4 num">
                    <template v-if="n.state === 'planned'"><span>~ {{ n.durationMin != null ? fmtDuration(n.durationMin) : "durée inconnue" }}</span></template>
                    <template v-else>
                      <span v-if="nodeDuration(n) != null">{{ fmtDuration(nodeDuration(n)!) }}</span>
                      <span v-if="nodeTokens(n) != null">{{ fmtTokens(nodeTokens(n)!) }}{{ n.members ? "" : " tok." }}</span>
                      <span v-if="n.cost != null">{{ fmtCost(n.cost) }}</span>
                    </template>
                  </div>
                </div>
              </foreignObject>
            </g>
          </svg>
        </div>

        <div v-if="tip" class="tip" role="tooltip" :style="{ left: tip.x + 'px', top: tip.y + 'px', width: TW + 'px' }">
          <p class="t-title">{{ tipFrom }} <UIcon name="i-lucide-arrow-right" class="inl" /> {{ nodeLabelOf(tip.e.to) }}</p>
          <template v-if="tip.e.planned">
            <div class="t-blk"><strong>À envoyer</strong><span>{{ txt(tip.e.sent) }}</span></div>
          </template>
          <template v-else>
            <div class="t-blk"><strong><UIcon name="i-lucide-arrow-up-right" /> Envoyé<template v-if="tip.e.sent.atMin != null"> · {{ ago(tip.e.sent.atMin) }}</template></strong><span>{{ txt(tip.e.sent) }}</span></div>
            <div class="t-blk"><strong><UIcon name="i-lucide-arrow-down-left" /> Renvoyé<template v-if="tip.e.returned?.atMin != null"> · {{ ago(tip.e.returned.atMin) }}</template></strong><span v-if="tip.e.returned">{{ txt(tip.e.returned) }}</span><span v-else class="muted">Retour attendu</span></div>
          </template>
          <p v-if="tipGroup" class="t-hint">Groupe de {{ tipGroup.members!.length }} sessions : premier envoi, dernier retour.</p>
          <p class="t-hint">Cliquer pour le détail complet</p>
        </div>
      </div>
    </template>

    <div v-if="selNode || selEdge" class="inspector" aria-live="polite">
      <template v-if="selNode">
        <header class="ihead">
          <h3>{{ selNode.label }}</h3>
          <span class="chip" :class="STATE[selNode.state]!.cls"><UIcon :name="STATE[selNode.state]!.icon" :class="{ spin: selNode.state === 'running' }" /> {{ STATE[selNode.state]!.text }}</span>
          <span class="mono muted">{{ selNode.agent }}</span>
          <span class="grow" />
          <UButton v-if="selNode.sessionId" :to="`/sessions/${selNode.sessionId}`" icon="i-lucide-arrow-right" trailing size="sm" color="primary" variant="soft">{{ selNode.members ? "Entrer dans la dernière session" : "Entrer dans la session" }}</UButton>
          <UButton icon="i-lucide-x" size="sm" color="neutral" variant="ghost" aria-label="Fermer l'inspecteur" @click="sel = null" />
        </header>
        <p v-if="selNode.state === 'planned'" class="muted">Session prévue par le plan, pas encore lancée.<template v-if="selNode.durationMin != null"> Durée estimée : ~ {{ fmtDuration(selNode.durationMin) }}.</template></p>
        <dl v-else class="facts num">
          <div v-if="nodeDuration(selNode) != null"><dt>Durée</dt><dd>{{ fmtDuration(nodeDuration(selNode)!) }}</dd></div>
          <div v-if="selNode.turns != null"><dt>Tours</dt><dd>{{ selNode.turns }}</dd></div>
          <template v-if="selNode.tokens">
            <div><dt>Tokens entrée</dt><dd>{{ fmtTokens(selNode.tokens.in) }}</dd></div>
            <div><dt>Tokens sortie</dt><dd>{{ fmtTokens(selNode.tokens.out) }}</dd></div>
            <div><dt>Cache</dt><dd>{{ fmtTokens(selNode.tokens.cache) }}</dd></div>
          </template>
          <div v-if="selNode.cost != null"><dt>Coût</dt><dd>{{ fmtCost(selNode.cost) }}</dd></div>
        </dl>
        <div v-if="selNode.members" class="members">
          <h4>{{ selNode.members.length }} sessions, de la plus récente à la plus ancienne</h4>
          <ul class="mlist" tabindex="0" aria-label="Sessions du groupe">
            <li v-for="m in [...selNode.members].reverse()" :key="m.id">
              <span class="mst" :class="STATE[m.state]!.cls"><UIcon :name="STATE[m.state]!.icon" /> {{ sessionState(m.state) }}</span>
              <NuxtLink v-if="m.sessionId" :to="`/sessions/${m.sessionId}`" class="mono mid">{{ m.sessionId }}</NuxtLink><span v-else class="mono mid muted">{{ m.label }}</span>
              <span class="muted">{{ m.label }}</span>
              <span class="num muted">{{ nodeDuration(m) != null ? fmtDuration(nodeDuration(m)!) : "" }}</span>
            </li>
          </ul>
        </div>
        <div v-if="inEdges.length || outEdges.length" class="links">
          <div v-if="inEdges.length"><span class="muted">Reçoit de</span>
            <UButton v-for="e in inEdges" :key="e.id" size="xs" color="neutral" variant="outline" @click="selectEdge(e.id)">{{ nodeLabelOf(e.from) }}</UButton></div>
          <div v-if="outEdges.length"><span class="muted">Délègue à</span>
            <UButton v-for="e in outEdges" :key="e.id" size="xs" color="neutral" variant="outline" @click="selectEdge(e.id)">{{ nodeLabelOf(e.to) }}</UButton></div>
        </div>
      </template>

      <template v-else-if="selEdge">
        <header class="ihead">
          <h3>{{ nodeLabelOf(selEdge.from) }} <UIcon name="i-lucide-arrow-right" class="inl" /> {{ nodeLabelOf(selEdge.to) }}</h3>
          <span v-if="selEdge.planned" class="chip plan"><UIcon name="i-lucide-circle-dashed" /> Planifiée</span>
          <span class="grow" />
          <UButton icon="i-lucide-x" size="sm" color="neutral" variant="ghost" aria-label="Fermer l'inspecteur" @click="sel = null" />
        </header>
        <div class="io">
          <section class="blk">
            <h4><UIcon name="i-lucide-arrow-right" /> Envoyé <span v-if="!selEdge.planned && selEdge.sent.atMin != null" class="muted">{{ ago(selEdge.sent.atMin) }}</span></h4>
            <template v-if="selEdge.planned"><p class="muted">Pas encore envoyé.</p><p>Prévu : {{ selEdge.sent.summary }}</p></template>
            <template v-else><p>{{ selEdge.sent.summary }}</p><pre v-if="selEdge.sent.payload" class="mono">{{ selEdge.sent.payload }}</pre></template>
          </section>
          <section class="blk">
            <h4><UIcon name="i-lucide-arrow-left" /> Renvoyé <span v-if="selEdge.returned?.atMin != null && !selEdge.planned" class="muted">{{ ago(selEdge.returned.atMin) }}</span></h4>
            <p v-if="selEdge.planned" class="muted">Pas encore renvoyé.</p>
            <p v-else-if="!selEdge.returned" class="muted">Pas encore renvoyé : le retour est attendu.</p>
            <template v-else><p>{{ selEdge.returned.summary }}</p><pre v-if="selEdge.returned.payload" class="mono">{{ selEdge.returned.payload }}</pre></template>
          </section>
        </div>
      </template>
    </div>
    <p v-else-if="hasKids" class="hint muted">Survolez un nœud ou une flèche pour lire les messages ; cliquez pour le détail complet. Flèches ↑ ↓ pour suivre le temps.</p>
  </section>
</template>

<style scoped>
.sg { display: flex; flex-direction: column; gap: 14px; font-family: var(--sk-font-ui); color: var(--sk-ink); }
.bar { display: flex; flex-wrap: wrap; gap: 10px 20px; align-items: center; justify-content: space-between; }
.legend { display: flex; flex-wrap: wrap; gap: 6px 16px; list-style: none; margin: 0; padding: 0; font-size: 12px; color: var(--sk-ink2); }
.legend li { display: inline-flex; align-items: center; gap: 5px; }
.toggle { display: inline-flex; align-items: center; gap: 8px; font-size: 13px; color: var(--sk-ink2); cursor: pointer; }
.empty, .hint { margin: 0; font-size: 13px; color: var(--sk-ink2); }
.muted { color: var(--sk-ink3); }

.run { --c: var(--sk-info); } .human { --c: var(--sk-human); } .ok { --c: var(--sk-ok); }
.bad { --c: var(--sk-bad); } .wait { --c: var(--sk-ink2); } .plan { --c: var(--sk-ink3); }
.legend li :deep(svg), .chip :deep(svg) { color: var(--c, var(--sk-ink2)); }
.spin { animation: sg-spin 2.6s linear infinite; }
@keyframes sg-spin { to { transform: rotate(360deg); } }

.stage { position: relative; }
.scroll[data-tall] { max-height: 700px; overflow-y: auto; align-items: flex-start; border-block: 1px solid var(--sk-line); }
.scroll { overflow-x: auto; padding-bottom: 4px; scrollbar-width: thin; display: flex; justify-content: center; }
svg { display: block; overflow: visible; font-family: var(--sk-font-ui); flex: none; }
.life { stroke: var(--sk-line2); stroke-width: 1.2; }
.sdot { stroke: var(--sk-line2); stroke-width: 1; }
.stext2 { fill: var(--sk-ink2); font-size: 11.5px; font-weight: 600; }

.edge { cursor: pointer; outline: none; transition: opacity .2s; }
.edge .hit { fill: none; stroke: transparent; stroke-width: 20; pointer-events: stroke; }
.edge .sent { fill: none; stroke: var(--sk-ink2); stroke-width: 1.8; stroke-dasharray: 1; stroke-dashoffset: 0; animation: sg-draw .6s cubic-bezier(.16, 1, .3, 1) both; }
.edge .back { fill: none; stroke: var(--sk-ink3); stroke-width: 1.1; stroke-dasharray: 4 4; animation: sg-fade .6s ease-out both; }
.edge .back.missing { opacity: .4; }
.edge.planned .sent { stroke: var(--sk-ink3); stroke-dasharray: 5 5; animation: sg-fade .6s ease-out both; }
.edge .dot { fill: var(--sk-ink2); }
.edge:hover .sent, .edge:focus-visible .sent, .edge.sel .sent { stroke: var(--sk-accent); stroke-width: 2.4; }
.edge:hover .back, .edge:focus-visible .back, .edge.sel .back { stroke: var(--sk-accent); }
.edge:hover .dot, .edge:focus-visible .dot, .edge.sel .dot { fill: var(--sk-accent); }
.edge:focus-visible .hit { stroke: color-mix(in srgb, var(--sk-accent) 28%, transparent); }
.arrow { fill: none; stroke: var(--sk-ink2); stroke-width: 1.4; stroke-linecap: round; stroke-linejoin: round; }
.arrow.back { stroke: var(--sk-ink3); }
.edge.dim { opacity: .3; }
.ifo { overflow: visible; pointer-events: none; }
.mi { width: 12px; height: 12px; color: var(--sk-ink3); }
.mi.ghost { opacity: .45; }
.edge:hover .mi, .edge.sel .mi { color: var(--sk-accent); }
@keyframes sg-draw { from { stroke-dashoffset: 1; } to { stroke-dashoffset: 0; } }
@keyframes sg-fade { from { opacity: 0; } }
@media (prefers-reduced-motion: reduce) { .edge .sent, .edge .back, .spin { animation: none; } }

.tip { position: absolute; z-index: 5; pointer-events: none; display: flex; flex-direction: column; gap: 8px; padding: 10px 12px; background: var(--sk-raised); color: var(--sk-ink); border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); box-shadow: 0 6px 18px rgb(0 0 0 / .18); font-size: 12.5px; }
.tip p { margin: 0; }
.t-title { font-weight: 600; display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.inl { color: var(--sk-ink3); }
.t-blk { display: flex; flex-direction: column; gap: 2px; line-height: 1.4; }
.t-blk strong { font-size: 11.5px; font-weight: 600; color: var(--sk-ink2); display: inline-flex; align-items: center; gap: 4px; }
.t-hint { font-size: 11px; color: var(--sk-ink3); }

.node { cursor: pointer; outline: none; transition: opacity .2s; }
.node .box { fill: var(--sk-raised); stroke: var(--sk-line2); stroke-width: 1; }
.node.hub .box { stroke: var(--sk-ink3); stroke-width: 1.4; }
.node.human .box { stroke: var(--sk-human); stroke-width: 1.6; }
.node.bad .box { stroke: var(--sk-bad); }
.node .box.stack { fill: var(--sk-sunk); }
.chev { flex: none; margin-left: auto; width: 14px; height: 14px; color: var(--sk-ink3); }
.groups { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
.groups li { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 12px; font-size: 13px; }
.members { display: flex; flex-direction: column; gap: 6px; } .members h4 { margin: 0; font-size: 13px; font-weight: 600; }
.mlist { list-style: none; margin: 0; padding: 0; max-height: 260px; overflow-y: auto; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); font-size: 12.5px; }
.mlist li { display: grid; grid-template-columns: 110px minmax(0, 1fr) minmax(0, 1fr) auto; gap: 10px; align-items: center; padding: 4px 10px; border-bottom: 1px solid var(--sk-line); }
.mlist li:last-child { border-bottom: 0; } .mst { display: inline-flex; align-items: center; gap: 5px; } .mst :deep(svg) { color: var(--c, var(--sk-ink2)); }
.mid { color: var(--sk-accent); overflow: hidden; text-overflow: ellipsis; }
.node.ghost .box { fill: var(--sk-surface); stroke: var(--sk-line2); stroke-dasharray: 5 4; }
.node:hover .box { stroke: var(--sk-accent); }
.node:focus-visible .box { stroke: var(--sk-accent); stroke-width: 2.5; }
.node.sel .box { stroke: var(--sk-accent); stroke-width: 2.2; }
.node.dim { opacity: .38; }
.fo { pointer-events: none; overflow: hidden; }
.ncontent { box-sizing: border-box; height: 100%; padding: 9px 12px; display: flex; flex-direction: column; justify-content: space-between; color: var(--sk-ink); }
.l1 { display: flex; align-items: center; gap: 7px; min-width: 0; }
.si { flex: none; width: 16px; height: 16px; color: var(--c, var(--sk-ink2)); }
.nlabel { font-size: 13px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.agent { font-size: 11px; color: var(--sk-ink2); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.l3 { display: flex; justify-content: space-between; gap: 8px; font-size: 11.5px; color: var(--sk-ink2); white-space: nowrap; }
.l4 { display: flex; gap: 8px; font-size: 11.5px; color: var(--sk-ink2); white-space: nowrap; }
.node.ghost .ncontent, .node.ghost .nlabel { color: var(--sk-ink3); }

/* inspecteur */
.inspector { display: flex; flex-direction: column; gap: 12px; padding: 14px 0 0; border-top: 1px solid var(--sk-line); }
.ihead { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; }
.ihead h3 { margin: 0; font-size: 15px; font-weight: 600; text-wrap: balance; display: inline-flex; align-items: center; gap: 6px; }
.inl { color: var(--sk-ink3); }
.grow { flex: 1; }
.chip { display: inline-flex; align-items: center; gap: 5px; font-size: 12px; color: var(--sk-ink2); border: 1px solid var(--sk-line2); border-radius: 999px; padding: 1px 9px; }
.facts { display: flex; flex-wrap: wrap; gap: 8px 28px; margin: 0; }
.facts div { display: flex; flex-direction: column; gap: 1px; }
.facts dt { font-size: 12px; color: var(--sk-ink3); }
.facts dd { margin: 0; font-size: 14px; font-weight: 600; }
.links { display: flex; flex-direction: column; gap: 6px; font-size: 13px; }
.links > div { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.io { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; }
@media (max-width: 760px) { .io { grid-template-columns: 1fr; } }
.blk { min-width: 0; display: flex; flex-direction: column; gap: 8px; }
.blk h4 { margin: 0; display: flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 600; }
.blk h4 .muted { font-weight: 400; font-size: 12px; }
.blk p { margin: 0; font-size: 13px; max-width: 70ch; line-height: 1.5; }
.blk pre { margin: 0; max-height: 240px; overflow: auto; white-space: pre-wrap; word-break: break-word; font-size: 12px; line-height: 1.55; background: var(--sk-sunk); color: var(--sk-ink); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); padding: 10px 12px; }
</style>
