<script setup lang="ts">
import JournalProto from "~/prototype/journal/JournalProto.vue";   // PROTOTYPE JETABLE 2026-11-03-d3

// Le présentateur de la page d'une carte : l'orchestrateur lit et décide, le chrome gère le DOM, la page pose des valeurs dans son gabarit.
const o = useCardPageOrchestrator();
const { card, detail, siblings, totals, status, loadError, reload, queueLine, closing, closeError, closeCard, showClose, focus, groups, tabs, tab, labelOf, missing, marks, manualObs, proto, deliverables, exchanges, protoVariant } = o;

const route = useRoute();
const pageEl = ref<HTMLElement | null>(null);
const headEl = ref<HTMLElement | null>(null);
const panelEl = ref<HTMLElement | null>(null);
const { compact, scrollToPanel } = useCardPageChrome({ page: pageEl, head: headEl, panel: panelEl }, () => !!route.query.vue);

function setTab(id: string, scroll = true) {
  if (o.setTab(id) && scroll) scrollToPanel();
}
// Cliquer une étape ouvre son onglet par défaut (re-clic : retire le focus, l'onglet reste).
watch(focus, (f) => { if (f) setTab(o.mainTab(f)); });
</script>

<template>
  <div v-if="card" ref="pageEl" class="page">
    <CardCompactHead v-model:focus="focus" :card="card" :detail="detail" :siblings="siblings" :totals="totals" :shown="compact" />
    <div ref="headEl"><CardHead :card="card" :detail="detail" :siblings="siblings" /></div>
    <p v-if="card.awaitingMerge" class="pub" :title="L.card.awaitingMergeHint"><UIcon name="i-lucide-git-pull-request" class="size-3.5" />{{ L.card.awaitingMerge }}<a v-if="card.publishPr" :href="card.publishPr.url" target="_blank" rel="noopener">{{ L.card.seePr }}<UIcon name="i-lucide-external-link" class="size-3" /></a></p>
    <p v-else-if="card.unpublished" class="pub" :title="L.card.awaitingPublishHint"><UIcon name="i-lucide-upload" class="size-3.5" />{{ L.card.awaitingPublish }}<a v-if="card.publishPr" :href="card.publishPr.url" target="_blank" rel="noopener">{{ L.card.seePr }}<UIcon name="i-lucide-external-link" class="size-3" /></a></p>
    <p v-if="queueLine" class="queue" :data-state="card.testQueue?.state" role="status"><UIcon :name="card.testQueue?.state === 'running' ? 'i-lucide-flask-conical' : 'i-lucide-list-ordered'" class="size-3.5" aria-hidden="true" />{{ queueLine }}</p>
    <div v-if="showClose" class="close-row">
      <button type="button" class="close" :disabled="closing" @click="closeCard(card.task)"><UIcon name="i-lucide-circle-x" class="size-4" />{{ L.card.close }}</button>
      <span v-if="closeError" class="bad" role="alert">{{ closeError }}</span>
    </div>
    <CardStepStrip v-model:focus="focus" :card="card" :detail="detail" :totals="totals" />
    <CardStepSummary :card="card" :detail="detail" :focus="focus" :tabs="tabs.map((t) => t.id)" @open-tab="setTab" />

    <CardScopeWait v-if="card.scopeWait" :scope="card.scopeWait" />
    <main class="main">
      <CardTabRail :groups="groups" :active="tab" :counts="marks.counts" :states="marks.states" :label-of="labelOf" :is-empty="marks.empty" :manual-open="manualObs" @select="setTab" @move="(id) => setTab(id, false)" @toggle="(_, o) => (manualObs = o)">
        <p v-if="status === 'loading'" class="later" role="status">{{ L.card.loading }}</p>
        <p v-else-if="status === 'error'" class="later bad" role="alert">{{ L.card.detailUnavailable }} : {{ loadError }} <button type="button" class="retry" @click="reload()">{{ L.card.retry }}</button></p>
        <p v-if="missing.length" class="later">{{ L.card.comingWhen }} : {{ missing.join(", ") }}.</p>
      </CardTabRail>
      <div :id="`panel-${tab}`" ref="panelEl" class="panel" role="tabpanel" :aria-labelledby="`tab-${tab}`" tabindex="0">
        <CardExchangesPane v-if="tab === 'echanges'" :card="card" :detail="detail" :rows="exchanges" />
        <CardFramingPane v-else-if="tab === 'cadrage'" :card="card" :detail="detail" />
        <CardPistesPane v-else-if="tab === 'pistes'" :card="card" :detail="detail" />
        <CardQuestionsPane v-else-if="tab === 'questions'" :card="card" :detail="detail" />
        <CardPrototypePane v-else-if="tab === 'prototype'" :screens="proto" />
        <CardConceptionPane v-else-if="tab === 'conception'" :card="card" :detail="detail" :screens="proto" />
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
        <CardJournalPane v-else :card="card" :detail="detail" :focus="focus" />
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
.later.bad { color: var(--sk-bad); } .retry { border: 0; background: none; padding: 0; font: inherit; color: var(--sk-accent); text-decoration: underline; text-underline-offset: 3px; cursor: pointer; }
.later { margin: 0; padding: 0 10px; font-size: 12.5px; line-height: 1.45; color: var(--sk-ink3); }
.panel { scroll-margin-top: 112px; scroll-margin-bottom: calc(var(--bar-h, 92px)); min-width: 0; padding-top: 4px; outline: none; min-height: 320px; }
.panel:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 4px; }
@media (max-width: 1050px) {
  .main { grid-template-columns: 1fr; gap: 16px; }
}
</style>
