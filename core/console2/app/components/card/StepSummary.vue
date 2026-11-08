<script setup lang="ts">
import type { Card, CardDetail, StepId } from "~/data/types";
type Tab = "cadrage" | "livraison" | "pistes" | "questions" | "diff" | "tests" | "ecrans" | "metriques" | "sessions" | "postmortem";
const props = defineProps<{ card: Card; detail: CardDetail; focus: StepId | null; tabs?: string[] }>();
const gateway = useCapabilities();   // dans setup() : un `useCapabilities()` dans un computed s'exécute hors composant (avertissement inject())
const usage = computed(() => gateway.has("card-usage"));
const emit = defineEmits<{ "open-tab": [tab: Tab] }>();

const stepId = computed<StepId>(() => props.focus ?? props.detail.steps.find((s) => s.status === "now")?.step ?? props.card.step);
const metric = computed(() => props.detail.steps.find((s) => s.step === stepId.value));
const planned = computed(() => metric.value?.status === "planned");
const ROLE: Record<string, string> = {
  framing: "Une session de cadrage rédige la proposition à partir du problème.",
  "awaiting-verdict": "Le cadrage attend ton verdict.",
  building: "Une session de build applique le cadrage validé sur une branche.",
  review: "Une session indépendante relit le diff et les checks.",
  delivering: "PR de la carte : rebase sur origin/main, tests, puis fusion (ou attente d’une fusion humaine).",
  delivered: "PR fusionnée dans origin/main.",
};
const TRIGGER: Record<string, string> = {
  framing: "Démarre quand tu décris le problème.",
  "awaiting-verdict": "Démarre quand le cadrage est rédigé.",
  building: "Démarre après ton go sur le cadrage.",
  review: "Démarre quand la construction est terminée.",
  delivering: "Démarre quand la review est passée.",
  delivered: "Arrive quand la fusion est vérifiée.",
};
const A = {
  cadrage: { tab: "cadrage", label: "Cadrage", icon: "i-lucide-file-text" },
  questions: { tab: "questions", label: "Questions", icon: "i-lucide-message-circle-question" },
  sessions: { tab: "sessions", label: "Sessions", icon: "i-lucide-git-fork" },
  diff: { tab: "diff", label: "Diff", icon: "i-lucide-git-compare" },
  pistes: { tab: "pistes", label: "Pistes", icon: "i-lucide-split" },
  tests: { tab: "tests", label: "Tests", icon: "i-lucide-flask-conical" },
  ecrans: { tab: "ecrans", label: "Écrans", icon: "i-lucide-monitor-smartphone" },
  metriques: { tab: "metriques", label: "Métriques", icon: "i-lucide-gauge" },
  livraison: { tab: "livraison", label: "Livraison", icon: "i-lucide-rocket" },
  postmortem: { tab: "postmortem", label: "Post-mortem", icon: "i-lucide-clipboard-check" },
} as const;
const ARTIFACTS: Record<string, { tab: Tab; label: string; icon: string }[]> = {
  framing: [A.cadrage, A.pistes],
  "awaiting-verdict": [A.questions, A.pistes, A.cadrage],
  building: [A.diff, A.tests, A.livraison],
  validation: [A.ecrans, A.diff, A.tests, A.metriques],
  review: [A.diff, A.tests, A.ecrans, A.metriques, A.livraison],
  delivering: [A.postmortem, A.tests, A.livraison],
  delivered: [A.postmortem, A.tests, A.livraison],
};
// Seuls les artefacts dont l'onglet existe sont proposés (sur un vrai cœur, le reste est masqué).
const artifacts = computed(() => (ARTIFACTS[stepId.value] ?? []).filter((a) => !props.tabs || props.tabs.includes(a.tab)));
// Les nœuds-groupes se déplient en leurs sessions : le résumé compte des sessions, jamais des groupes.
const sessions = computed(() => props.detail.graph.nodes.filter((n) => n.step === stepId.value && n.state !== "planned").flatMap((n) => n.members ?? [n]).filter((n) => n.sessionId));
// Au-delà de 4 sessions, les 3 plus récentes seulement ; le reste se déplie dans une liste bornée.
const MANY = 4, RECENT = 3;
const allSessions = ref(false);
const many = computed(() => sessions.value.length > MANY);
const recent = computed(() => (many.value ? sessions.value.slice(-RECENT) : sessions.value));
const older = computed(() => (many.value ? sessions.value.slice(0, -RECENT) : []));
const iterations = computed(() => (stepId.value === "building" ? (props.detail.core?.delivery?.iterations.length ?? 0) : 0));
// Une livraison arrêtée sans reprise : l'étape courante ne dit jamais « en cours ».
const dstatus = computed(() => cardDeliveryStatus(props.card, props.detail.core?.delivery));
const stopped = computed(() => dstatus.value.kind === "stopped" && stepId.value === props.card.step);
const events = computed(() => props.detail.journal.filter((e) => e.step === stepId.value).slice(0, 3));
const stateLabel = computed(() => (stopped.value ? "arrêtée" : planned.value ? "planifiée" : metric.value?.status === "now" ? "en cours" : "faite"));
const sessionLabel = (s: string) => ({ running: "active", "waiting-human": "attend l'humain", done: "terminée", failed: "échec", queued: "en file" })[s] ?? s;
</script>

<template>
  <section class="sum" :aria-label="`Étape ${stepLabel(stepId)}`" :data-state="metric?.status" :data-stopped="stopped || undefined">
    <div class="line1">
      <h2><span class="pip" :style="{ background: stepTint(stepId) }" />{{ stepLabel(stepId) }}</h2>
      <span class="tag">{{ stateLabel }}</span>
      <span v-if="metric && detail.reduced" class="num facts">{{ metric.status === "now" ? `depuis ${fmtDuration(card.sinceMin)}` : "" }}</span>
      <span v-else-if="metric && (metric.min > 0 || planned)" class="num facts">
        <template v-if="planned"><template v-if="metric.min > 0">~ {{ fmtDuration(metric.min) }} estimées</template></template>
        <template v-else>{{ fmtDuration(metric.min) }}<template v-if="metric.humanWaitMin"> dont {{ fmtDuration(metric.humanWaitMin) }} d'attente humaine</template> <template v-if="usage && metric.tokens.in + metric.tokens.out">· {{ fmtTokens(metric.tokens.in + metric.tokens.out) }} tokens · {{ fmtCost(metric.cost) }}</template></template>
      </span>
      <p class="role">
      <template v-if="stopped"><UIcon name="i-lucide-triangle-alert" class="size-4 warn" aria-hidden="true" /> <b>Livraison arrêtée</b> : {{ dstatus.cause }}. Le cœur ne la relance pas seul.</template>
      <template v-else-if="planned">Pas encore commencée. {{ TRIGGER[stepId] }}</template>
      <template v-else>{{ ROLE[stepId] }}<template v-if="stepId === 'delivered' && card.deliveryMin"> Délai de livraison : <span class="num">{{ card.deliveryMin }} min</span>.</template></template>
    </p>
    </div>
    <div v-if="!planned" class="cols">
      <div v-if="sessions.length" class="grp">
        <span class="k">Sessions</span>
        <span v-if="many" class="total num">{{ sessions.length }} sessions<template v-if="iterations"> · {{ iterations }} itérations</template></span>
        <button v-if="many" type="button" class="chip more" :aria-expanded="allSessions" aria-controls="sum-sessions" @click="allSessions = !allSessions"><UIcon :name="allSessions ? 'i-lucide-chevron-up' : 'i-lucide-chevron-down'" class="size-3.5" />{{ allSessions ? "Replier" : `+${older.length} autres` }}</button>
        <NuxtLink v-for="n in recent" :key="n.id" :to="`/sessions/${n.sessionId}`" class="chip"><span class="led" :data-state="n.state" />{{ n.label }} <span class="mono sid">{{ n.sessionId }}</span><span class="st">{{ sessionLabel(n.state) }}</span></NuxtLink>
        <ul v-if="many && allSessions" id="sum-sessions" class="olds" :aria-label="`Les ${older.length} sessions plus anciennes`">
          <li v-for="n in older" :key="n.id"><NuxtLink :to="`/sessions/${n.sessionId}`" class="chip"><span class="led" :data-state="n.state" />{{ n.label }} <span class="mono sid">{{ n.sessionId }}</span><span class="st">{{ sessionLabel(n.state) }}</span></NuxtLink></li>
        </ul>
      </div>
      <div class="grp">
        <span class="k">Artefacts</span>
        <button v-for="a in detail.reduced ? [A.cadrage] : artifacts" :key="a.tab" type="button" class="chip" @click="emit('open-tab', a.tab)"><UIcon :name="a.icon" class="size-3.5" />{{ a.label }}</button>
      </div>
    </div>
    <ul v-if="focus && events.length && !planned" class="ev" aria-label="Derniers événements de l'étape">
      <li v-for="e in events" :key="e.id"><span class="num when">{{ ago(e.atMin) }}</span><span>{{ e.text }}</span></li>
    </ul>
  </section>
</template>

<style scoped>
.sum { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 28px; padding: 10px 0 12px; border-top: 1px solid var(--sk-line); border-bottom: 1px solid var(--sk-line); }
.line1 { display: flex; align-items: baseline; flex-wrap: wrap; gap: 4px 12px; }
h2 { margin: 0; display: inline-flex; align-items: center; gap: 8px; font-size: 15px; font-weight: 600; }
.pip { width: 10px; height: 10px; border-radius: 99px; border: 1px solid var(--sk-line2); }
.tag { font-size: 12px; color: var(--sk-ink2); padding: 1px 8px; border: 1px solid var(--sk-line2); border-radius: 99px; }
.sum[data-state="now"] .tag { color: var(--sk-ink); border-color: var(--sk-accent); }
.sum[data-state="planned"] .tag { border-style: dashed; color: var(--sk-ink3); }
.facts { font-size: 12.5px; color: var(--sk-ink2); }
.role { margin: 0; flex: 1 1 320px; max-width: 70ch; font-size: 14px; line-height: 1.45; color: var(--sk-ink); text-wrap: pretty; }
.sum[data-state="planned"] .role { color: var(--sk-ink2); }
.cols { display: flex; flex-wrap: wrap; gap: 8px 28px; }
.grp { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.k { font-size: 12px; color: var(--sk-ink3); margin-right: 2px; }
.chip { display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; border: 1px solid var(--sk-line2); border-radius: 99px; background: none; color: var(--sk-ink); font: inherit; font-size: 12.5px; text-decoration: none; cursor: pointer; }
.chip:hover { background: var(--sk-sunk); } .chip:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.sid { font-size: 11px; color: var(--sk-ink3); } .st { color: var(--sk-ink3); font-size: 11.5px; }
.led { width: 7px; height: 7px; border-radius: 99px; background: var(--sk-ink3); }
.led[data-state="running"] { background: var(--sk-ok); } .led[data-state="waiting-human"] { background: var(--sk-human); } .led[data-state="failed"] { background: var(--sk-bad); } .led[data-state="done"] { background: var(--sk-ink3); }
.total { font-size: 12.5px; color: var(--sk-ink2); margin-right: 4px; }
.olds { flex: 1 0 100%; margin: 4px 0 0; padding: 6px; list-style: none; display: flex; flex-wrap: wrap; gap: 5px; max-height: 168px; overflow-y: auto; border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); background: var(--sk-sunk); }
.sum[data-stopped] .tag { color: var(--sk-bad); border: 1px dashed var(--sk-bad); font-weight: 600; } .warn { color: var(--sk-bad); vertical-align: -2px; }
.ev { flex: 1 0 100%; margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 2px; font-size: 12.5px; color: var(--sk-ink2); }
.ev li { display: flex; gap: 10px; } .when { color: var(--sk-ink3); min-width: 88px; white-space: nowrap; }
</style>
