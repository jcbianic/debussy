<script setup lang="ts">
// Le board décrit (operating/board-self.yaml), dessiné en deux vues pleine largeur : le kanban (les colonnes côte à côte, chaque étape en carte avec
// ses conditions d'entrée et de sortie) et le workflow (la ligne principale en chaîne, les étapes optionnelles en branches pointillées, chaque flèche
// avec sa condition et son verdict). Présentation seule : tout vient de `kanbanOf`, `workflowOf` et `conditionsOf` (utils/boardFlow.ts), les mots de
// L.boardDef ; le composant ne lit rien, n'applique aucune règle et n'a ni v-html ni dépendance.
import { conditionsOf, kanbanOf, workflowOf } from "~/utils/boardFlow";
import type { BoardFlow, FlowStep, WorkflowEdge } from "~/utils/boardFlow";
import { defaultView } from "~/composables/useBoardFiles";
import type { BoardView } from "~/composables/useBoardFiles";

const props = defineProps<{ flow: BoardFlow }>();
const T = L.boardDef;
const view = ref<BoardView>(defaultView());
const views: BoardView[] = ["kanban", "workflow"];

const columns = computed(() => kanbanOf(props.flow));
const wf = computed(() => workflowOf(props.flow));
const labels = computed(() => new Map(props.flow.steps.map((s) => [s.id, s.label])));
const labelOf = (id: string) => labels.value.get(id) ?? id;
const lines = (s: FlowStep) => conditionsOf(s, labelOf);

// Workflow : les flèches de la chaîne (d'une étape de la ligne principale à la suivante) se posent entre les deux cartes ; les autres sortent sous leur étape.
const chainEdges = (i: number): WorkflowEdge[] => {
  const a = wf.value.path[i], b = wf.value.path[i + 1];
  return a && b ? wf.value.edges.filter((e) => e.kind === "forward" && e.from === a.id && e.to === b.id) : [];
};
const chained = computed(() => new Set(wf.value.path.flatMap((s, i) => chainEdges(i).map((e) => `${e.from}>${e.to}`))));
const branchesOf = (id: string) => wf.value.edges.filter((e) => e.from === id && !chained.value.has(`${e.from}>${e.to}`));
const asidesOf = (id: string) => wf.value.asides.filter((a) => a.anchor === id);
const pathIds = computed(() => new Set(wf.value.path.map((s) => s.id)));
const loose = computed(() => wf.value.asides.filter((a) => !a.anchor || !pathIds.value.has(a.anchor)));
const verdict = (v: string | null) => (v ? T.verdicts[v] ?? v : null);
const glyph = (k: WorkflowEdge["kind"]) => (k === "back" ? "↩" : k === "aside" ? "⇢" : "→");
</script>

<template>
  <div class="flow">
    <div class="bar">
      <div class="toggle" role="group" :aria-label="T.viewAria">
        <UButton v-for="v in views" :key="v" :label="T.view[v]" size="sm" color="neutral" :variant="view === v ? 'solid' : 'outline'" :aria-pressed="view === v" @click="view = v" />
      </div>
    </div>

    <div v-if="view === 'kanban'" class="kanban" :style="{ '--cols': columns.length }">
      <section v-for="c in columns" :key="c.id" class="kcol" :aria-labelledby="`bf-col-${c.id}`">
        <h4 :id="`bf-col-${c.id}`">{{ c.label }} <span class="num n">{{ c.steps.length }}</span></h4>
        <article v-for="s in c.steps" :key="s.id" class="step" :class="{ optional: s.optional }">
          <header>
            <b>{{ s.label }}</b>
            <UBadge v-if="s.optional" :label="T.optional" color="neutral" variant="subtle" size="sm" />
          </header>
          <ul v-if="lines(s).enters.length" class="conds" :aria-label="T.enters">
            <li v-for="(t, i) in lines(s).enters" :key="i"><span class="mk" aria-hidden="true">→</span>{{ t }}</li>
          </ul>
          <ul v-if="lines(s).exits.length" class="conds" :aria-label="T.exits">
            <li v-for="(t, i) in lines(s).exits" :key="i"><span class="mk" aria-hidden="true">↦</span>{{ t }}</li>
          </ul>
        </article>
      </section>
    </div>

    <div v-else class="wf">
      <ol class="chain" :aria-label="T.view.workflow">
        <template v-for="(s, i) in wf.path" :key="s.id">
          <li class="node">
            <article class="step">
              <header><b>{{ s.label }}</b></header>
            </article>
            <ul v-if="branchesOf(s.id).length" class="edges">
              <li v-for="(e, j) in branchesOf(s.id)" :key="j" class="edge" :class="e.kind">
                <span class="mk" aria-hidden="true">{{ glyph(e.kind) }}</span>
                <span><b>{{ labelOf(e.to) }}</b><UBadge v-if="verdict(e.verdict)" :label="verdict(e.verdict)!" color="neutral" variant="subtle" size="sm" class="vd" /><br>{{ e.when }}</span>
              </li>
            </ul>
            <article v-for="a in asidesOf(s.id)" :key="a.step.id" class="step optional aside">
              <header><b>{{ a.step.label }}</b><UBadge :label="T.optional" color="neutral" variant="subtle" size="sm" /></header>
              <ul class="edges">
                <li v-for="(e, j) in wf.edges.filter((x) => x.from === a.step.id)" :key="j" class="edge" :class="e.kind">
                  <span class="mk" aria-hidden="true">{{ glyph(e.kind) }}</span>
                  <span><b>{{ labelOf(e.to) }}</b><UBadge v-if="verdict(e.verdict)" :label="verdict(e.verdict)!" color="neutral" variant="subtle" size="sm" class="vd" /><br>{{ e.when }}</span>
                </li>
              </ul>
            </article>
          </li>
          <li v-if="i < wf.path.length - 1" class="link" :class="{ none: !chainEdges(i).length }" :aria-hidden="chainEdges(i).length ? undefined : true">
            <div v-for="(e, j) in chainEdges(i)" :key="j" class="edge forward">
              <span class="arrow" aria-hidden="true">→</span>
              <span><UBadge v-if="verdict(e.verdict)" :label="verdict(e.verdict)!" color="neutral" variant="subtle" size="sm" class="vd" /> {{ e.when }}</span>
            </div>
          </li>
        </template>
        <li v-if="loose.length" class="node">
          <article v-for="a in loose" :key="a.step.id" class="step optional aside">
            <header><b>{{ a.step.label }}</b><UBadge :label="T.optional" color="neutral" variant="subtle" size="sm" /></header>
            <ul class="edges">
              <li v-for="(e, j) in wf.edges.filter((x) => x.from === a.step.id)" :key="j" class="edge" :class="e.kind">
                <span class="mk" aria-hidden="true">{{ glyph(e.kind) }}</span>
                <span><b>{{ labelOf(e.to) }}</b><UBadge v-if="verdict(e.verdict)" :label="verdict(e.verdict)!" color="neutral" variant="subtle" size="sm" class="vd" /><br>{{ e.when }}</span>
              </li>
            </ul>
          </article>
        </li>
      </ol>
    </div>
  </div>
</template>

<style scoped>
.flow { display: flex; flex-direction: column; gap: 12px; width: 100%; min-width: 0; font-size: 13px; color: var(--sk-ink); }
.bar { display: flex; justify-content: flex-end; }
.toggle { display: inline-flex; gap: 6px; }
.kanban { display: grid; grid-template-columns: repeat(var(--cols), minmax(260px, 1fr)); gap: 14px; width: 100%; overflow-x: auto; align-items: start; }
.kcol { min-width: 0; display: flex; flex-direction: column; gap: 10px; padding: 10px; border-radius: var(--sk-radius); background: var(--sk-sunk); }
.kcol h4 { margin: 0; font-size: 11.5px; text-transform: uppercase; letter-spacing: .06em; color: var(--sk-ink3); }
.n { margin-left: 4px; font-weight: 400; }
.step { display: flex; flex-direction: column; gap: 8px; padding: 10px 12px; border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); background: var(--sk-bg, #fff); }
.step.optional { border-style: dashed; }
.step header { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; font-size: 13.5px; }
.conds, .edges { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; font-size: 12.5px; color: var(--sk-ink2); }
.conds li { display: grid; grid-template-columns: 14px minmax(0, 1fr); gap: 0 6px; overflow-wrap: anywhere; }
.conds + .conds { padding-top: 6px; border-top: 1px solid var(--sk-line2); }
.mk { color: var(--sk-ink3); font-family: var(--sk-font-mono); }
.wf { width: 100%; overflow-x: auto; padding-bottom: 8px; }
.chain { list-style: none; margin: 0; padding: 0; display: flex; align-items: flex-start; gap: 0; min-width: max-content; }
.node { width: 250px; flex: none; display: flex; flex-direction: column; gap: 10px; }
.link { width: 170px; flex: none; padding: 0 8px; display: flex; flex-direction: column; gap: 6px; font-size: 11.5px; color: var(--sk-ink2); border-top: 2px solid var(--sk-line2); margin-top: 22px; }
.link.none { width: 24px; padding: 0; border-top-style: dotted; }
.edge { display: grid; grid-template-columns: 14px minmax(0, 1fr); gap: 0 6px; overflow-wrap: anywhere; }
.link .edge { padding-top: 4px; }
.edges .edge { padding-left: 8px; border-left: 2px solid var(--sk-line2); }
.edges .edge.aside { border-left-style: dashed; }
.arrow { color: var(--sk-ink3); }
.vd { margin: 0 4px; vertical-align: baseline; }
.aside { margin-left: 14px; }
</style>
