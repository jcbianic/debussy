<script setup lang="ts">
import type { StepId } from "~/data/types";
import JournalProto from "~/prototype/journal/JournalProto.vue";   // PROTOTYPE JETABLE 2026-11-03-d3
import { openAsks } from "~/utils/exchanges";
import { useCardDeliverables, useCardExchanges, useCardProto } from "~/composables/card-detail/load";

const route = useRoute();
const { card: find, closable } = useConsole();

const taskId = computed(() => String(route.params.id));
const snapCard = computed(() => find(taskId.value));
// Sans snapshot, le layout affiche l'état de liaison : « introuvable » n'a de sens que sur des données reçues.
const { snapshot } = useCapabilities();
if (!snapCard.value && snapshot.value) throw createError({ statusCode: 404, statusMessage: L.card.notFound, fatal: true });
useHead({ title: computed(() => `${snapCard.value?.task} · ${brandNameOf(snapshot.value)}`) });

const cd = useCardDetail(taskId);
const { detail, status, loadError, reload, openQuestions, siblings, totals, draftCount, full } = cd;
const { has, can } = useCapabilities();
// Le prototype (`card-proto`) : les écrans servis par le cœur avant le Go ; l'onglet n'existe que s'il y en a.
const proto = useCardProto(taskId);
// Les livrables (`card-deliverables`) : ce que la carte a déposé hors paires et prototype ; l'onglet n'existe que s'il y en a.
const deliverables = useCardDeliverables(taskId);
// Les échanges (`card-exchanges`) : le journal d'une carte orchestrée ; l'onglet n'existe que pour elle.
const exchanges = useCardExchanges(taskId);
// Le délai de livraison d'une carte livrée : celui du snapshot, sinon celui du détail du cœur.
const card = computed(() => {
  const c = snapCard.value;
  const m = detail.value.core?.deliveryMin;
  return c && c.deliveryMin === undefined && m !== undefined ? { ...c, deliveryMin: Math.max(1, Math.round(m)) } : c;
});
// La file de tests : une ligne sous l'en-tête, relue à l'heure courante de la console.
const nowMs = useState<number>("now", () => Date.now());
const queueLine = computed(() => (card.value?.testQueue ? testQueueLine(card.value.testQueue, nowMs.value) : undefined));
// Ajouts du composable en cours d'extension : lus de façon défensive.
const runningCount = computed<number>(() => unref((cd as any).runningCount) ?? 0);
const artDraftCount = computed<number>(() => unref((cd as any).artDraftCount) ?? 0);

// Fermer la carte : le cœur interrompt ce qui tourne pour elle ; la fiche passe à « Fermé » au snapshot suivant.
const { closing, error: closeError, closeCard } = useCloseCard();
// Arrêtée ou bloquée, la barre Verdict porte déjà « Fermer » : la ligne du bas n'est plus l'emplacement.
const barClose = computed(() => !!card.value && (!!card.value.blocked || cardDeliveryStatus(card.value, detail.value.core?.delivery).kind === "stopped"));

// Étape mise en avant : partagée entre la bande, le résumé, le graphe et le journal. ?etape= sert aux liens de démo.
const STEP_IDS = ["framing", "awaiting-verdict", "building", "review", "landing", "delivered"];
const fromQuery = String(route.query.etape ?? "");
const focus = ref<StepId | null>(STEP_IDS.includes(fromQuery) ? (fromQuery as StepId) : null);
watch(taskId, () => (focus.value = null));
// L'Accueil propose de reprendre la dernière fiche ouverte.
watch(taskId, (id) => rememberCard(id), { immediate: true });

// Navigation verticale groupée ; l'actif vit dans ?vue=. Un onglet n'apparaît que si sa donnée existe vraiment :
// sur un vrai cœur, ce que le cœur ne produit pas est masqué (jamais simulé) ; la démo mock garde tout.
const GROUPS = [
  { name: L.card.groups.exchanges, pip: "", tabs: [{ id: "echanges", label: L.card.tabs.echanges }] },
  { name: L.card.groups.framing, pip: "framing", tabs: [{ id: "cadrage", label: L.card.tabs.cadrage }, { id: "pistes", label: L.card.tabs.pistes }, { id: "questions", label: L.card.tabs.questions }, { id: "prototype", label: L.card.tabs.prototype }] },
  { name: L.card.groups.review, pip: "review", tabs: [{ id: "diff", label: L.card.tabs.diff }, { id: "tests", label: L.card.tabs.tests }, { id: "ecrans", label: L.card.tabs.ecrans }, { id: "metriques", label: L.card.tabs.metriques }] },
  { name: L.card.groups.delivery, pip: "delivered", tabs: [{ id: "livraison", label: L.card.tabs.livraison }, { id: "livrables", label: L.card.tabs.livrables }, { id: "postmortem", label: L.card.tabs.postmortem }] },
  { name: L.card.groups.observability, pip: "", tabs: [{ id: "dag", label: L.card.tabs.dag }, { id: "sessions", label: L.card.tabs.sessions }, { id: "orchestration", label: L.card.tabs.orchestration }, { id: "journal", label: L.card.tabs.journal }] },
] as const;
type TabId = (typeof GROUPS)[number]["tabs"][number]["id"];
type Group = { name: string; pip: string; tabs: { id: TabId; label: string }[] };
const hasTab = (id: TabId): boolean => {
  const d = detail.value;
  switch (id) {
    // Le fil du journal : seulement pour une carte dont le journal est en mode orchestrated (le cœur ne sert `exchanges` que pour elle).
    case "echanges": return has("card-exchanges") && !!d.core?.exchanges;
    // Le DAG de session : seulement pour une carte orchestrée (le cœur ne sert `exchanges` que pour elle) ; lu à part, au cœur, jamais simulé.
    case "dag": return !!d.core?.exchanges;
    case "cadrage": return true;
    // Vrai cœur : un onglet n'existe que si le cœur a produit sa section (un cadrage sans question ni piste n'en a pas).
    case "pistes": return full.value ? has("card-pistes") : !!d.pistes;
    case "questions": return full.value ? has("card-questions") : d.questions.length > 0;
    // Le prototype n'est jamais simulé : seulement les écrans que le cœur sert (`card-proto`).
    case "prototype": return has("card-proto") && proto.value.length > 0;
    // Démo mock : fiche complète simulée. Vrai cœur : l'onglet existe dès que la section est servie (le diff peut manquer pour une carte précise).
    case "diff": return full.value ? has("card-diff") : !!d.diff;
    case "tests": return d.runs.length > 0 || has("card-runs");
    case "ecrans": return has("card-visual");
    case "metriques": return full.value ? has("card-metrics") : !!d.metrics;
    // Démo mock : toujours l'onglet. Cœur : seulement pour une carte livrée (le cœur sert alors le post-mortem, « à écrire » ou « écrit »).
    case "postmortem": return full.value ? has("card-postmortem") : !!d.core?.postmortem;
    case "livraison": return !!d.core?.delivery;
    // Les livrables ne sont jamais simulés : seulement ceux que le cœur sert (`card-deliverables`).
    case "livrables": return has("card-deliverables") && deliverables.value.length > 0;
    case "sessions": return d.graph.nodes.length > 0;
    // Le fil n'existe qu'après le premier message humain : le cœur offre `message`, donc l'onglet sert à écrire le premier.
    case "orchestration": return d.core?.exchanges ? false : full.value ? has("card-thread") : d.thread !== undefined || cd.can.value.message || can("ask");
    case "journal": return d.journal.length > 0 || !!d.core?.journal;
  }
};
// Sur un vrai cœur, « Orchestration » devient le fil de la tâche : le moteur est un orchestrateur, pas un agent à qui parler en direct.
const labelOf = (t: { id: TabId; label: string }) => (t.id === "orchestration" && !full.value ? L.card.tabs.thread : t.label);
const SHOWN = computed<Group[]>(() => (GROUPS as unknown as Group[]).map((g) => ({ ...g, tabs: g.tabs.filter((t) => hasTab(t.id)) })).filter((g) => g.tabs.length));
const TABS = computed(() => SHOWN.value.flatMap((g) => g.tabs));
// Ce qui manque vraiment, dit en une ligne sous le rail.
const MISSING: [Parameters<typeof has>[0], string][] = [["card-diff", L.card.missing.diff], ["card-visual", L.card.missing.visual], ["card-metrics", L.card.missing.metrics], ["card-pistes", L.card.missing.pistes], ["card-questions", L.card.missing.questions], ["card-postmortem", L.card.missing.postmortem], ["card-comments", L.card.missing.comments], ["card-thread", L.card.missing.thread], ["card-usage", L.card.missing.usage]];
const missing = computed(() => MISSING.filter(([f]) => !has(f)).map(([, label]) => label));
// Onglet par défaut d'une étape (clic sur l'étape, et onglet initial de la page) : le premier disponible.
const PREFER: Record<string, TabId[]> = {
  framing: ["echanges", "cadrage"], "awaiting-verdict": ["echanges", "questions", "cadrage"], building: ["echanges", "dag", "sessions", "livraison", "journal"], "go-sent": ["echanges", "dag", "journal", "sessions"], validation: ["echanges", "ecrans", "diff", "tests", "metriques"],
  review: ["diff", "tests", "livraison", "sessions"], landing: ["postmortem", "livraison", "tests"], delivered: ["postmortem", "livraison", "tests"],
};
// Une livraison arrêtée s'ouvre sur son onglet Livraison : c'est là que l'arrêt et sa cause se lisent.
const stoppedNow = computed(() => !!card.value && cardDeliveryStatus(card.value, detail.value.core?.delivery).kind === "stopped");
const mainTab = (step: string): TabId => (stoppedNow.value && step === card.value?.step && TABS.value.some((x) => x.id === "livraison") ? "livraison" : (PREFER[step] ?? ["sessions"]).find((t) => TABS.value.some((x) => x.id === t)) ?? "cadrage");
const activeStep = computed(() => focus.value ?? card.value!.step);
// Le groupe de l'onglet par défaut de l'étape active est mis en avant.
const hot = (g: { tabs: readonly { id: string }[] }) => g.tabs.some((t) => t.id === mainTab(activeStep.value));
const nodeCount = computed(() => detail.value.graph.nodes.filter((n) => n.state !== "planned").reduce((t, n) => t + (n.members?.length ?? 1), 0));
const defaultTab = computed<TabId>(() => mainTab(focus.value ?? card.value!.step));
const ALIAS: Record<string, TabId> = { preuves: "tests" };
// PROTOTYPE JETABLE 2026-11-03-d3 : la variante du Journal (?variant=A|B|C), absente hors prototype.
const protoVariant = computed(() => { const v = String(route.query.variant ?? ""); return ["A", "B", "C"].includes(v) ? v : ""; });
const tab = computed<TabId>(() => { const v = String(route.query.vue ?? ""); return TABS.value.find((t) => t.id === (ALIAS[v] ?? v))?.id ?? defaultTab.value; });

// Défilement conditionnel : seulement si le panneau n'est pas déjà bien visible (haut sous les éléments collants,
// et au moins MIN_VISIBLE px entre son haut et la barre d'action).
const STICKY = 52 + 44; // en-tête de l'app + en-tête compact
const MIN_VISIBLE = 420;
const pageEl = ref<HTMLElement | null>(null);
const headEl = ref<HTMLElement | null>(null);
const compact = ref(false);
const panelEl = ref<HTMLElement | null>(null);
function scrollToPanel(instant = false) {
  nextTick(() => {
    const el = panelEl.value;
    if (!el) return;
    const barH = (pageEl.value?.querySelector<HTMLElement>("section.bar")?.offsetHeight) ?? 76;
    const top = el.getBoundingClientRect().top;
    if (top >= STICKY && window.innerHeight - barH - top >= MIN_VISIBLE) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({ top: window.scrollY + top - STICKY - 16, behavior: instant || reduce ? "auto" : "smooth" });
  });
}
function setTab(id: string, scroll = true) {
  if (!TABS.value.some((t) => t.id === id)) return;
  if (route.query.vue !== id) navigateTo({ path: route.path, query: { ...route.query, vue: id } }, { replace: true });
  if (scroll) scrollToPanel();
}
// Cliquer une étape ouvre son onglet par défaut (re-clic : retire le focus, l'onglet reste).
watch(focus, (f) => { if (f) setTab(mainTab(f)); });
const hasPistes = computed(() => !!detail.value.pistes?.pistes.length);
const keys = computed(() => detail.value.proofs?.keys ?? detail.value.visual?.keys ?? []);
const metricsAlert = computed(() => (detail.value.metrics ?? []).filter((m) => m.state !== "ok").length);
const runs = computed(() => detail.value.runs ?? []);
const running = computed(() => runningCount.value > 0 || runs.value.some((r) => r.state === "running"));
// Les runs vont du plus récent au plus ancien.
const lastFail = computed(() => runs.value.length > 0 && runs.value[0]!.state === "fail");
const staleKeys = computed(() => (detail.value.proofs ? detail.value.proofs.keys.some((k) => k.freshness === "stale") : (detail.value.visual?.keys ?? []).some((k) => k.commit !== detail.value.visual?.head)));
const counts = computed<Partial<Record<TabId, number>>>(() => ({
  echanges: openAsks(exchanges.value).length,
  questions: openQuestions.value.length,
  pistes: detail.value.pistes?.pistes.length ?? 0,
  prototype: proto.value.length,
  tests: runs.value.length,
  ecrans: keys.value.length,
  metriques: metricsAlert.value,
  diff: detail.value.diff?.files.length ?? 0,
  sessions: nodeCount.value,
  livraison: detail.value.core?.delivery?.iterations.length ?? 0,
  livrables: deliverables.value.length,
  journal: detail.value.journal.length,
}));
// Entrées sans contenu : visibles mais atténuées.
const empty = (id: string) => (id === "pistes" && !hasPistes.value) || (id === "ecrans" && !keys.value.length) || (id === "metriques" && !detail.value.metrics?.length) || (id === "tests" && !runs.value.length);
const tabEls = ref<HTMLElement[]>([]);
function onKey(e: KeyboardEvent, i: number) {
  const n = TABS.value.length;
  const to = { ArrowDown: (i + 1) % n, ArrowUp: (i - 1 + n) % n, ArrowRight: (i + 1) % n, ArrowLeft: (i - 1 + n) % n, Home: 0, End: n - 1 }[e.key as string];
  if (to === undefined) return;
  e.preventDefault();
  setTab(TABS.value[to]!.id, false);
  nextTick(() => tabEls.value[to]?.focus());
}

// Hauteur de la barre d'action : réserve de défilement en bas, pour ce qui prend le focus au-dessus d'elle.
// Le focus dans la barre (sa note, ses boutons) n'a pas de réserve : la barre est collante, donc toujours visible. Avec la réserve,
// le curseur de la note tombait dans la zone réservée et le navigateur défilait la page jusqu'en bas pour le « montrer », au focus
// puis à chaque touche (proposition 2026-11-04-d7). La barre grandit ainsi vers le haut, par-dessus le contenu, sans défilement.
let ro: ResizeObserver | undefined;
let io: IntersectionObserver | undefined;
onMounted(() => {
  const bar = pageEl.value?.querySelector<HTMLElement>("section.bar");
  let inBar = false;
  const apply = () => { const h = (bar?.offsetHeight ?? 76) + 16; pageEl.value?.style.setProperty("--bar-h", `${h}px`); document.documentElement.style.scrollPaddingBottom = inBar ? "" : `${h}px`; };
  apply();
  // focusout : relatedTarget est ce qui reçoit le focus ; d'un contrôle de la barre à un autre, la réserve reste levée.
  bar?.addEventListener("focusin", () => { inBar = true; apply(); });
  bar?.addEventListener("focusout", (e) => { inBar = e.relatedTarget instanceof Node && bar.contains(e.relatedTarget); apply(); });
  if (bar && "ResizeObserver" in window) { ro = new ResizeObserver(apply); ro.observe(bar); }
  if (headEl.value && "IntersectionObserver" in window) {
    io = new IntersectionObserver(([e]) => { compact.value = !!e && !e.isIntersecting && e.boundingClientRect.bottom < STICKY; }, { rootMargin: `-${52}px 0px 0px 0px` });
    io.observe(headEl.value);
  }
  if (route.query.vue) scrollToPanel(true);
});
onBeforeUnmount(() => { ro?.disconnect(); io?.disconnect(); document.documentElement.style.scrollPaddingBottom = ""; });
</script>

<template>
  <div v-if="card" ref="pageEl" class="page">
    <CardCompactHead v-model:focus="focus" :card="card" :detail="detail" :siblings="siblings" :totals="totals" :shown="compact" />
    <div ref="headEl"><CardHead :card="card" :detail="detail" :siblings="siblings" /></div>
    <p v-if="card.awaitingMerge" class="pub" :title="L.card.awaitingMergeHint"><UIcon name="i-lucide-git-pull-request" class="size-3.5" />{{ L.card.awaitingMerge }}<a v-if="card.publishPr" :href="card.publishPr.url" target="_blank" rel="noopener">{{ L.card.seePr }}<UIcon name="i-lucide-external-link" class="size-3" /></a></p>
    <p v-else-if="card.unpublished" class="pub" :title="L.card.awaitingPublishHint"><UIcon name="i-lucide-upload" class="size-3.5" />{{ L.card.awaitingPublish }}<a v-if="card.publishPr" :href="card.publishPr.url" target="_blank" rel="noopener">{{ L.card.seePr }}<UIcon name="i-lucide-external-link" class="size-3" /></a></p>
    <p v-if="queueLine" class="queue" :data-state="card.testQueue?.state" role="status"><UIcon :name="card.testQueue?.state === 'running' ? 'i-lucide-flask-conical' : 'i-lucide-list-ordered'" class="size-3.5" aria-hidden="true" />{{ queueLine }}</p>
    <div v-if="closable(card) && !barClose" class="close-row">
      <button type="button" class="close" :disabled="closing" @click="closeCard(card.task)"><UIcon name="i-lucide-circle-x" class="size-4" />{{ L.card.close }}</button>
      <span v-if="closeError" class="bad" role="alert">{{ closeError }}</span>
    </div>
    <CardStepStrip v-model:focus="focus" :card="card" :detail="detail" :totals="totals" />
    <CardStepSummary :card="card" :detail="detail" :focus="focus" :tabs="TABS.map((t) => t.id)" @open-tab="setTab" />

    <CardScopeWait v-if="card.scopeWait" :scope="card.scopeWait" />
    <main class="main">
      <div class="rail" role="tablist" :aria-label="L.card.content" aria-orientation="vertical">
        <div v-for="g in SHOWN" :key="g.name" class="grp" :data-hot="hot(g) || undefined">
          <span class="gname"><span v-if="g.pip" class="pip" :style="{ background: stepTint(g.pip) }" aria-hidden="true" />{{ g.name }}</span>
          <button
            v-for="t in g.tabs" :id="`tab-${t.id}`" :key="t.id" :ref="(el) => { if (el) tabEls[TABS.findIndex((x) => x.id === t.id)] = el as HTMLElement }" type="button" role="tab"
            :aria-selected="tab === t.id" :aria-controls="`panel-${t.id}`" :tabindex="tab === t.id ? 0 : -1" class="tab" :data-empty="empty(t.id) || undefined"
            @click="setTab(t.id)" @keydown="onKey($event, TABS.findIndex((x) => x.id === t.id))"
          >
            <span class="tl">{{ labelOf(t) }}</span>
            <span v-if="t.id === 'echanges' && detail.core?.exchanges?.awaiting" class="dot" :aria-label="L.card.exchanges.awaiting" />
            <span v-if="t.id === 'questions' && openQuestions.length" class="dot" aria-label="à traiter" />
            <span v-if="t.id === 'pistes' && detail.pistes && !detail.pistes.chosen" class="dot" aria-label="piste à choisir" />
            <span v-if="t.id === 'ecrans' && staleKeys" class="dot warn" aria-label="captures périmées" />
            <span v-if="t.id === 'tests' && running" class="ring" aria-label="en cours" />
            <UIcon v-else-if="t.id === 'tests' && lastFail" name="i-lucide-x" class="size-3.5 fail" aria-label="dernier run en échec" />
            <span v-if="counts[t.id]" class="cnt num" :class="{ warn: t.id === 'metriques' }">{{ counts[t.id] }}</span>
            <span v-if="t.id === 'diff' && (draftCount || artDraftCount)" class="cnt draft num" :title="`${draftCount + artDraftCount} brouillon(s) de commentaire`">{{ draftCount + artDraftCount }} <UIcon name="i-lucide-message-square-text" class="size-3" /></span>
          </button>
        </div>
        <p v-if="status === 'loading'" class="later" role="status">{{ L.card.loading }}</p>
        <p v-else-if="status === 'error'" class="later bad" role="alert">{{ L.card.detailUnavailable }} : {{ loadError }} <button type="button" class="retry" @click="reload()">{{ L.card.retry }}</button></p>
        <p v-if="missing.length" class="later">{{ L.card.comingWhen }} : {{ missing.join(", ") }}.</p>
      </div>
      <div :id="`panel-${tab}`" ref="panelEl" class="panel" role="tabpanel" :aria-labelledby="`tab-${tab}`" tabindex="0">
        <CardExchangesPane v-if="tab === 'echanges'" :card="card" :detail="detail" :rows="exchanges" />
        <CardFramingPane v-else-if="tab === 'cadrage'" :card="card" :detail="detail" />
        <CardPistesPane v-else-if="tab === 'pistes'" :card="card" :detail="detail" />
        <CardQuestionsPane v-else-if="tab === 'questions'" :card="card" :detail="detail" />
        <CardPrototypePane v-else-if="tab === 'prototype'" :screens="proto" />
        <CardDiffPane v-else-if="tab === 'diff'" :detail="detail" />
        <CardTestsPane v-else-if="tab === 'tests'" :detail="detail" />
        <CardDeliveryPane v-else-if="tab === 'livraison'" :card="card" :detail="detail" />
        <CardDeliverablesPane v-else-if="tab === 'livrables'" :files="deliverables" />
        <CardScreensPane v-else-if="tab === 'ecrans'" :detail="detail" />
        <CardMetricsPane v-else-if="tab === 'metriques'" :detail="detail" />
        <CardPostmortemPane v-else-if="tab === 'postmortem'" :card="card" :detail="detail" />
        <CardOrchestrationPane v-else-if="tab === 'orchestration'" :card="card" :detail="detail" />
        <CardSessionDag v-else-if="tab === 'dag'" :card="card" />
        <CardSessionGraph v-else-if="tab === 'sessions'" :detail="detail" :focus="focus" />
        <!-- PROTOTYPE JETABLE 2026-11-03-d3 : ?variant=A|B|C montre les variantes du Journal ; sans lui, le Journal actuel. -->
        <JournalProto v-else-if="protoVariant" :detail="detail" :variant="protoVariant" />
        <CardJournalPane v-else :detail="detail" :focus="focus" />
      </div>
    </main>

    <CardVerdict :card="card" :detail="detail" @open-tab="setTab" />
  </div>
</template>

<style scoped>
.page { padding: 20px 28px 48px; display: flex; flex-direction: column; gap: 20px; }
.pub { margin: -8px 0 0; display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; font-weight: 600; color: var(--sk-warn); }
.queue { margin: -8px 0 0; display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; font-weight: 600; color: var(--sk-ink2); } .queue[data-state="queued"] { color: var(--sk-warn); }
.pub a { color: inherit; display: inline-flex; align-items: center; gap: 3px; margin-left: 6px; font-weight: 500; }
.close-row { display: flex; align-items: center; gap: 12px; margin-top: -8px; }
.close { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: none; color: var(--sk-ink2); font-size: 13px; cursor: pointer; }
.close:hover:not(:disabled), .close:focus-visible { color: var(--sk-ink); border-color: var(--sk-ink3); } .close:disabled { opacity: .5; cursor: progress; }
.close-row .bad { color: var(--sk-bad); font-size: 13px; }
.main { min-height: calc(100dvh - 112px - var(--bar-h, 92px)); min-width: 0; display: grid; grid-template-columns: 200px minmax(0, 1fr); gap: 32px; align-items: start; }
.rail { position: sticky; top: 108px; max-height: calc(100dvh - 108px - var(--bar-h, 92px)); overflow-y: auto; display: flex; flex-direction: column; gap: 12px; padding: 4px 0 8px; }
.later.bad { color: var(--sk-bad); } .retry { border: 0; background: none; padding: 0; font: inherit; color: var(--sk-accent); text-decoration: underline; text-underline-offset: 3px; cursor: pointer; }
.later { margin: 0; padding: 0 10px; font-size: 12.5px; line-height: 1.45; color: var(--sk-ink3); }
.grp { display: flex; flex-direction: column; gap: 2px; }
.gname { display: flex; align-items: center; gap: 7px; padding: 0 10px 4px; font-size: 12px; color: var(--sk-ink3); }
.grp[data-hot] .gname { color: var(--sk-ink); font-weight: 600; }
.pip { width: 8px; height: 8px; border-radius: 99px; border: 1px solid var(--sk-line2); }
.tab { display: flex; align-items: center; gap: 8px; padding: 5px 10px; border: 0; border-radius: var(--sk-radius); background: none; color: var(--sk-ink2); font: inherit; font-size: 13.5px; font-weight: 500; cursor: pointer; text-align: left; }
.tl { flex: 1; }
.tab:hover { color: var(--sk-ink); background: color-mix(in oklab, var(--sk-sunk) 60%, transparent); }
.tab[aria-selected="true"] { color: var(--sk-ink); font-weight: 700; background: var(--sk-sunk); }
.tab:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: -2px; }
.cnt { font-size: 11.5px; padding: 0 6px; border-radius: 99px; background: var(--sk-sunk); color: var(--sk-ink2); line-height: 1.6; display: inline-flex; align-items: center; gap: 3px; }
.tab[aria-selected="true"] .cnt { background: var(--sk-raised); }
.cnt.draft { background: var(--sk-human-bg); color: var(--sk-ink); }
.dot { width: 8px; height: 8px; border-radius: 99px; background: var(--sk-human); }
.tab[data-empty] .tl { color: var(--sk-ink3); }
.ring { width: 9px; height: 9px; border-radius: 99px; border: 2px solid var(--sk-accent); border-top-color: transparent; animation: spin 1s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
.fail { color: var(--sk-bad); }
.dot.warn { background: var(--sk-warn); }
.cnt.warn { background: var(--sk-warn); color: #fff; }
.panel { scroll-margin-top: 112px; scroll-margin-bottom: calc(var(--bar-h, 92px)); min-width: 0; padding-top: 4px; outline: none; min-height: 320px; }
.panel:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 4px; }
@media (max-width: 1050px) {
  .main { grid-template-columns: 1fr; gap: 16px; }
  .rail { position: static; flex-direction: row; gap: 4px 16px; overflow-x: auto; border-bottom: 1px solid var(--sk-line); }
  .grp { flex-direction: row; align-items: center; gap: 2px; flex: none; }
  .gname { padding: 0 4px 0 0; }
}
</style>
