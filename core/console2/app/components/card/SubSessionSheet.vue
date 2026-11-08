<script setup lang="ts">
// La sous-session d'un nœud du DAG, en bottom sheet pleine largeur (~92 % de haut) : entête avec ◀ ▶ entre les sous-agents, puis la consigne de départ,
// le livrable et le message au coordinateur, les artefacts, ce que l'orchestrateur en retient, le budget et le fil. Présentation seule : tout vient du
// modèle `subSession` (utils/sessionDag.ts), le fil est lu par le conteneur (SessionDag), les textes sont dans L.card.dag.sheet ; aucun v-html.
import type { AgentThreadView } from "../../../contract-guildery/orchestrated";
import { agentBudget, agentThreadTarget, sheetKey } from "~/utils/sessionDag";
import type { SubSessionView } from "~/utils/sessionDag";

const props = defineProps<{ sub?: SubSessionView; thread?: AgentThreadView | null }>();
const open = defineModel<boolean>("open", { default: false });
const emit = defineEmits<{ select: [id: string]; closed: [] }>();
const D = L.card.dag;
const S = D.sheet;

const node = computed(() => props.sub?.node);
const isAgent = computed(() => node.value?.kind === "agent");
// Les puces du nœud : l'heure, la durée, « en direct », le modèle, les appels, le run, puis le budget (coût et jetons).
const meta = computed(() => {
  const n = node.value;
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
// ←/→ et Échap dans le sheet, écoutés sur le document tant qu'il est ouvert (la primitive n'a pas d'élément racine où les poser ; son piège à focus garde les
// frappes ici : le graphe ne les reçoit pas) : ←/→ le sous-agent d'avant ou d'après (rien aux bouts), Échap ferme.
// Échap est pris ici, en phase de capture, et arrêté : la primitive ne ferme que si l'événement n'est pas `defaultPrevented` et l'écoute sur `window`, où les
// defineShortcuts({ escape }) du dock et du menu passent avant elle et le préviennent (ils se déclenchent dès que le focus n'est pas dans un champ). Arrêté ici,
// l'événement n'atteint ni l'un ni l'autre : Échap ne ferme que le sheet, pas aussi le dock.
// À la fermeture, par Échap comme par le bouton, le focus ne revient pas au nœud d'où on est parti (la primitive le ferait) mais à celui que ◀ ▶ ont choisi :
// la primitive démonte alors son piège à focus, onCloseAutoFocus dit `closed` au conteneur, qui le rend au graphe, pour que ←/→ et Entrée y continuent.
function onKeydown(e: KeyboardEvent) {
  const t = e.target as HTMLElement | null;
  const k = sheetKey({ key: e.key, altKey: e.altKey, ctrlKey: e.ctrlKey, metaKey: e.metaKey, shiftKey: e.shiftKey, targetTag: t?.tagName ?? "", editable: !!t?.isContentEditable });
  if (!k) return;
  e.preventDefault();
  if (k === "close") { e.stopPropagation(); open.value = false; return; }
  const id = props.sub?.[k];
  if (id) emit("select", id);
}
watch(open, (o) => {
  if (o) document.addEventListener("keydown", onKeydown, true);
  else document.removeEventListener("keydown", onKeydown, true);
}, { flush: "post" });
onBeforeUnmount(() => document.removeEventListener("keydown", onKeydown, true));
function onCloseAutoFocus(e: Event) { e.preventDefault(); emit("closed"); }
const toolMax = computed(() => Math.max(1, ...(node.value?.tools ?? []).map((t) => t.n)));
// Les noms de commits et de tests se lisent mieux en chasse fixe.
const monoKey = (key: string) => key === "commits" || key === "tests";
const hasArtifacts = computed(() => !!props.sub && (props.sub.artifacts.files.length > 0 || props.sub.artifacts.commits.length > 0));
// Un agent montre toutes ses sections (vides dites) ; un autre nœud, seulement ce qu'il a.
const show = (has: unknown) => isAgent.value || !!has;

// Le fil défile dans sa colonne et reste en bas tant qu'il est en direct : une nouvelle étape se lit sans toucher à rien.
const threadBox = ref<HTMLElement | null>(null);
watch(() => [props.thread?.steps.length, props.thread?.live], async () => {
  if (!props.thread?.live) return;
  await nextTick();
  if (threadBox.value) threadBox.value.scrollTop = threadBox.value.scrollHeight;
}, { flush: "post" });
</script>

<template>
  <USlideover
    v-model:open="open" side="bottom"
    :ui="{ content: 'h-[92dvh] rounded-t-lg', wrapper: 'flex-1 min-w-0', body: 'p-0 sm:p-0 min-h-0' }"
    :content="{ onCloseAutoFocus }"
  >
    <template #title>{{ node?.title ?? S.title }}</template>
    <template #description>
      <template v-if="node">
        <span class="kind">{{ D.kinds[node.kind] }}<template v-if="node.digest"> · {{ D.digest }}</template> · {{ node.label }}</span>
        <span v-if="sub?.rank" class="rank num"> · {{ S.rank(sub.rank, sub.total) }}</span>
        <span v-if="node.running" class="live"> · {{ D.live }}</span>
      </template>
      <template v-else>{{ S.description }}</template>
    </template>
    <template #actions>
      <UButton :label="S.prev" color="neutral" variant="outline" size="sm" :aria-label="S.prevAria" :disabled="!sub?.prev" @click="sub?.prev && emit('select', sub.prev)" />
      <UButton :label="S.next" color="neutral" variant="outline" size="sm" :aria-label="S.nextAria" :disabled="!sub?.next" @click="sub?.next && emit('select', sub.next)" />
    </template>
    <template #close>
      <UButton icon="i-lucide-x" color="neutral" variant="ghost" size="sm" :aria-label="S.closeAria" />
    </template>
    <template #body>
      <div v-if="sub && node" class="sheet">
        <div class="col">
          <section v-if="show(sub.brief)" class="sec" aria-labelledby="ss-brief">
            <h4 id="ss-brief">{{ S.sections.brief }}</h4>
            <div v-if="sub.brief" class="box">{{ sub.brief }}</div>
            <p v-else class="empty">{{ S.empty.brief }}</p>
          </section>

          <section v-if="show(sub.returned)" class="sec" aria-labelledby="ss-returned">
            <h4 id="ss-returned">{{ S.sections.returned }}</h4>
            <div v-if="sub.returned" class="box" :class="{ plain: !!sub.returned.fields }">
              <dl v-if="sub.returned.fields" class="fields">
                <template v-for="f in sub.returned.fields" :key="f.key">
                  <dt>{{ D.panel.fields[f.key] ?? f.key }}</dt>
                  <dd v-if="f.kind === 'text'" :class="{ mono: monoKey(f.key) }">{{ f.text }}</dd>
                  <dd v-else-if="f.kind === 'list'" :class="{ mono: monoKey(f.key) }"><ul><li v-for="(it, i) in f.items" :key="i">{{ it }}</li></ul></dd>
                  <dd v-else><dl class="pairs"><template v-for="[k, v] in f.pairs" :key="k"><dt>{{ k }}</dt><dd :class="{ mono: monoKey(f.key) }">{{ v }}</dd></template></dl></dd>
                </template>
              </dl>
              <template v-else>{{ sub.returned.text }}</template>
            </div>
            <p v-else-if="node.running" class="empty">{{ S.running }}</p>
            <p v-else class="empty">{{ S.empty.returned }}</p>
          </section>

          <section v-if="show(hasArtifacts || sub.artifacts.partial)" class="sec" aria-labelledby="ss-artifacts">
            <h4 id="ss-artifacts">{{ S.sections.artifacts }}</h4>
            <template v-if="hasArtifacts">
              <div v-if="sub.artifacts.files.length" class="group">
                <h5>{{ S.files }}</h5>
                <ul class="paths"><li v-for="f in sub.artifacts.files" :key="f.path"><code :title="f.path">{{ f.short }}</code></li></ul>
              </div>
              <div v-if="sub.artifacts.commits.length" class="group">
                <h5>{{ S.commits }}</h5>
                <ul class="paths"><li v-for="c in sub.artifacts.commits" :key="c"><code>{{ c }}</code></li></ul>
              </div>
            </template>
            <p v-else class="empty">{{ S.empty.artifacts }}</p>
            <p v-if="sub.artifacts.partial" class="partial" role="note">{{ S.partial }}</p>
          </section>

          <section v-if="show(sub.kept)" class="sec" aria-labelledby="ss-kept">
            <h4 id="ss-kept">{{ S.sections.kept }}</h4>
            <div v-if="sub.kept" class="box kept">{{ sub.kept }}</div>
            <p v-else class="empty">{{ S.empty.kept }}</p>
          </section>
        </div>

        <div class="col right">
          <section class="sec" aria-labelledby="ss-budget">
            <h4 id="ss-budget">{{ isAgent ? S.sections.budget : S.sections.node }}</h4>
            <div class="meta"><span v-for="m in meta" :key="m">{{ m }}</span></div>
            <template v-if="sub.note"><h5>{{ D.panel.note }}</h5><div class="box">{{ sub.note }}</div></template>
            <template v-if="sub.command"><h5>{{ D.panel.command }}</h5><div class="box mono">{{ sub.command }}</div></template>
            <template v-if="node.tools?.length">
              <h5>{{ S.sections.tools }}</h5>
              <div class="bars"><div v-for="t in node.tools" :key="t.name"><span>{{ t.name }}</span><i :style="{ width: `${Math.round((t.n / toolMax) * 100)}%` }" /><b class="num">{{ t.n }}</b></div></div>
            </template>
            <template v-if="node.transcript"><h5>{{ D.panel.transcript }}</h5><div class="box mono">{{ node.transcript }}</div></template>
          </section>

          <section v-if="isAgent" class="sec grow" aria-labelledby="ss-thread" aria-live="polite">
            <h4 id="ss-thread">{{ S.sections.thread }}<small v-if="thread?.live" class="livenote"> · {{ D.panel.threadLive }}</small></h4>
            <ol v-if="thread?.steps.length" ref="threadBox" class="thread" aria-labelledby="ss-thread">
              <li v-for="(s, i) in thread.steps" :key="i"><span class="at">{{ clock(s.at) }}</span><span class="kd">{{ s.kind }}</span><span class="tx">{{ s.text }}</span></li>
            </ol>
            <p v-else-if="thread || !agentThreadTarget(node)" class="empty">{{ S.empty.thread }}</p>
          </section>
        </div>
      </div>
    </template>
  </USlideover>
</template>

<style scoped>
.kind { color: var(--sk-warn); font-weight: 600; letter-spacing: .04em; text-transform: uppercase; font-size: 12px; }
.rank, .live { white-space: nowrap; font-family: var(--sk-font-mono); font-size: 12px; color: var(--sk-ink2); }
.sheet { display: grid; grid-template-columns: minmax(0, 1fr); gap: 0; padding: 16px; font-size: 13.5px; color: var(--sk-ink); }
.col { min-width: 0; display: flex; flex-direction: column; gap: 14px; }
.right { margin-top: 14px; }
@media (min-width: 900px) {
  .sheet { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 0 24px; height: 100%; padding: 16px 24px; }
  .col { min-height: 0; overflow-y: auto; padding-right: 4px; }
  .right { margin-top: 0; }
  .grow { flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; }
  .grow .thread { flex: 1 1 0; max-height: none; }
}
.sec { min-width: 0; }
.sec h4 { margin: 0 0 6px; font-size: 11.5px; text-transform: uppercase; letter-spacing: .06em; color: var(--sk-ink3); }
.sec h5 { margin: 10px 0 4px; font-size: 11px; font-weight: 600; letter-spacing: .04em; color: var(--sk-ink3); }
.box { background: var(--sk-sunk); border-radius: var(--sk-radius); padding: 8px 10px; font-size: 13px; white-space: pre-wrap; overflow-wrap: anywhere; color: var(--sk-ink); }
.box.mono { font-family: var(--sk-font-mono); font-size: 12px; }
.box.kept { background: var(--st-delivered); border-left: 3px solid var(--sk-ok); }
.box.plain { white-space: normal; }
.empty { margin: 0; font-size: 12.5px; color: var(--sk-ink3); }
.partial { margin: 6px 0 0; font-size: 12.5px; color: var(--sk-warn); }
.livenote { text-transform: none; letter-spacing: 0; font-weight: 400; }
.fields, .fields dd, .fields ul { margin: 0; }
.fields dt { margin: 8px 0 2px; font-size: 11.5px; text-transform: uppercase; letter-spacing: .06em; color: var(--sk-ink3); overflow-wrap: anywhere; }
.fields dt:first-child { margin-top: 0; }
.fields dd { white-space: pre-wrap; overflow-wrap: anywhere; }
.fields ul { padding-left: 16px; }
.fields li { overflow-wrap: anywhere; }
.fields .mono { font-family: var(--sk-font-mono); font-size: 12px; }
.fields .pairs { margin: 0 0 0 4px; padding-left: 8px; border-left: 2px solid var(--sk-line2); }
.fields .pairs dt { margin: 4px 0 0; font-family: var(--sk-font-mono); font-size: 11px; text-transform: none; letter-spacing: 0; }
.group + .group { margin-top: 8px; }
.group h5 { margin-top: 0; }
.paths { list-style: none; margin: 0; padding: 0; display: grid; gap: 2px; }
.paths code { font-family: var(--sk-font-mono); font-size: 12px; color: var(--sk-ink2); overflow-wrap: anywhere; }
.meta { display: flex; flex-wrap: wrap; gap: 4px 12px; font-family: var(--sk-font-mono); font-size: 11.5px; color: var(--sk-ink3); }
.bars { display: grid; gap: 3px; }
.bars div { display: grid; grid-template-columns: 62px 1fr 26px; gap: 6px; align-items: center; font-family: var(--sk-font-mono); font-size: 11.5px; color: var(--sk-ink2); }
.bars i { display: block; height: 8px; background: var(--sk-accent); border-radius: 1px; opacity: .75; }
.thread { list-style: none; margin: 0; padding: 6px 8px; min-height: 200px; max-height: 60dvh; overflow-y: auto; background: var(--sk-sunk); border-radius: var(--sk-radius); font-family: var(--sk-font-mono); font-size: 11.5px; }
.thread li { display: grid; grid-template-columns: auto 44px minmax(0, 1fr); gap: 0 8px; padding: 1px 0; }
.thread .at, .thread .kd { color: var(--sk-ink3); }
.thread .tx { white-space: pre-wrap; overflow-wrap: anywhere; color: var(--sk-ink); }
</style>
