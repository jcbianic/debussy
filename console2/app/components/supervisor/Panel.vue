<script setup lang="ts">
// La fiche d'un task-master au-dessus du kanban (SUP-16, P1) : son identité (état, places, dernier réveil, mode, échecs, coût de sa
// famille contre son plafond), ses onglets Tickets · Incidents · Actions · Parler · Post-mortem (l'onglet dans l'URL), « Replier », et
// « Board complet » qui relâche le filtre. Au téléphone, l'en-tête se replie en lignes et les onglets défilent.
import type { SupervisionView } from "../../../contract-guildery/supervision";
import { panelHead, tabCounts, TM_TABS, type Tab } from "~/utils/supervisionBoard";
import { hhmmLocal } from "~/utils/cards";

const props = defineProps<{ view: SupervisionView; id: string; tab: Tab; now: number }>();
defineEmits<{ tab: [t: Tab]; clear: [] }>();
const inst = computed(() => props.view.instances.find((i) => i.id === props.id));
const head = computed(() => panelHead(props.view, props.id, hhmmLocal));
// Ce que les onglets ont lu (le nombre d'incidents de sa garde, de gestes) s'ajoute aux comptes de la vue ; remis à zéro au changement.
const read = ref<{ incidents?: number; actions?: number }>({});
watch(() => props.id, () => (read.value = {}));
const counts = computed(() => tabCounts(props.view, props.id, read.value));
const LABEL: Record<string, string> = { tickets: "Tickets", incidents: "Incidents", actions: "Actions", parler: "Parler", postmortem: "Post-mortem" };
const folded = ref(false);
// Au téléphone les onglets défilent : l'onglet choisi (celui de l'URL) est ramené en vue.
const tabsEl = ref<HTMLElement | null>(null);
function reveal() {
  const el = tabsEl.value?.querySelector<HTMLElement>('[aria-selected="true"]');
  if (tabsEl.value && el) tabsEl.value.scrollLeft = Math.max(0, el.offsetLeft - 12);
}
onMounted(reveal);
watch(() => props.tab, () => nextTick(reveal));
</script>

<template>
  <section v-if="inst && head" class="panel" :aria-label="`Fiche de ${id}`" data-testid="supervisor-panel">
    <header class="head">
      <div class="who">
        <h2><UIcon name="i-lucide-user-cog" class="size-5" /><span class="mono">{{ id }}</span></h2>
        <span class="pill" :data-state="head.state">{{ head.state }}</span>
        <span class="pips" :aria-label="head.cards"><span v-for="(p, k) in head.pips" :key="k" :data-pip="p" /></span>
        <span class="num">{{ head.cards }}</span>
        <span class="kv">Dernier réveil <b class="num">{{ head.wake }}</b></span>
        <span class="kv">Mode <span class="mode" :data-mode="view.mode">{{ head.mode }}</span></span>
        <span class="kv">{{ head.failures }}</span>
      </div>
      <div class="cost">
        <span class="lbl">Coût tm-{{ inst.board }}</span>
        <span class="bar" :data-over="head.cost.over || undefined"><span :style="{ width: `${head.cost.pct}%` }" /></span>
        <span class="num mono">{{ head.cost.text }}</span>
      </div>
      <div class="acts">
        <NuxtLink class="lnk" to="/control/supervision">Panneau de contrôle<UIcon name="i-lucide-arrow-right" class="size-3.5" /></NuxtLink>
        <UButton icon="i-lucide-x" label="Board complet" color="neutral" variant="outline" size="sm" @click="$emit('clear')" />
      </div>
    </header>
    <nav ref="tabsEl" class="tabs" role="tablist" aria-label="Onglets de la fiche">
      <button v-for="t in TM_TABS" :key="t" type="button" role="tab" :aria-selected="tab === t" @click="$emit('tab', t); folded = false">
        {{ LABEL[t] }}<span v-if="counts[t]" class="cnt num">{{ counts[t] }}</span>
      </button>
      <button type="button" class="fold" :aria-expanded="!folded" @click="folded = !folded"><UIcon :name="folded ? 'i-lucide-chevron-down' : 'i-lucide-chevron-up'" class="size-4" />{{ folded ? "Déplier" : "Replier" }}</button>
    </nav>
    <div v-if="!folded" class="body" role="tabpanel">
      <SupervisorTickets v-if="tab === 'tickets'" :instance="inst" :now="now" />
      <SupervisorIncidents v-else-if="tab === 'incidents'" :view="view" :id="id" :now="now" @count="(n) => (read = { ...read, incidents: n })" />
      <SupervisorActions v-else-if="tab === 'actions'" :view="view" :id="id" @count="(n) => (read = { ...read, actions: n })" />
      <SupervisorParler v-else-if="tab === 'parler'" :view="view" :id="id" :now="now" />
      <p v-else class="soon">Cet onglet n'est pas encore branché.</p>
    </div>
  </section>
</template>

<style scoped>
.panel { border: 1px solid var(--sk-line); border-top: 3px solid var(--sk-accent); border-radius: var(--sk-radius); background: var(--sk-raised); min-width: 0; }
.head { display: grid; grid-template-columns: 1fr auto; gap: 8px 16px; padding: 12px 16px 6px; }
.who { grid-column: 1 / -1; display: flex; flex-wrap: wrap; align-items: center; gap: 6px 14px; font-size: 13px; color: var(--sk-ink2); }
h2 { display: inline-flex; align-items: center; gap: 8px; margin: 0; font: 600 18px var(--sk-font-mono); color: var(--sk-ink); }
.pill { padding: 1px 9px; border-radius: 99px; background: var(--sk-sunk); color: var(--sk-ink2); font-size: 12px; font-weight: 600; }
.pill[data-state="en panne"] { background: color-mix(in oklab, var(--sk-bad) 15%, transparent); color: var(--sk-bad); }
.pill[data-state="réveillé"] { background: color-mix(in oklab, var(--sk-ok) 18%, transparent); color: var(--sk-ok); }
.pill[data-state="retiré"] { border: 1px dashed var(--sk-line2); background: none; }
.pips { display: inline-flex; gap: 2px; } .pips span { width: 9px; height: 9px; border: 1px solid var(--sk-ink3); border-radius: 2px; }
.pips [data-pip="ended"] { background: var(--sk-ink2); border-color: var(--sk-ink2); } .pips [data-pip="live"] { background: var(--sk-accent); border-color: var(--sk-accent); }
.kv b { color: var(--sk-ink); }
.mode { padding: 1px 8px; border: 1px dashed var(--sk-line2); border-radius: 99px; color: var(--sk-ink); font-size: 12px; }
.mode[data-mode="on"] { border-style: solid; border-color: var(--sk-ok); }
.cost { display: flex; align-items: center; gap: 10px; font-size: 13px; color: var(--sk-ink2); }
.bar { width: 90px; height: 5px; border-radius: 99px; background: var(--sk-sunk); overflow: hidden; } .bar span { display: block; height: 100%; background: var(--sk-accent); }
.bar[data-over] span { background: var(--sk-bad); }
.acts { display: flex; align-items: center; gap: 12px; justify-content: flex-end; }
.lnk { display: inline-flex; align-items: center; gap: 4px; color: var(--sk-accent); font: 600 13px var(--sk-font-ui); text-decoration: none; white-space: nowrap; }
.tabs { display: flex; align-items: stretch; gap: 4px; padding: 0 12px; border-bottom: 1px solid var(--sk-line); overflow-x: auto; scrollbar-width: thin; }
.tabs [role="tab"] { display: inline-flex; align-items: center; gap: 6px; padding: 10px 10px 9px; border: 0; border-bottom: 2px solid transparent; background: none; color: var(--sk-ink2); font: 500 14px var(--sk-font-ui); cursor: pointer; white-space: nowrap; }
.tabs [role="tab"][aria-selected="true"] { border-bottom-color: var(--sk-accent); color: var(--sk-ink); font-weight: 600; }
.cnt { padding: 0 7px; border-radius: 99px; background: var(--sk-sunk); color: var(--sk-ink2); font: 600 11.5px var(--sk-font-mono); }
.fold { margin-left: auto; display: inline-flex; align-items: center; gap: 4px; border: 0; background: none; color: var(--sk-ink2); font: 500 13px var(--sk-font-ui); cursor: pointer; white-space: nowrap; }
.body { padding: 12px 16px 14px; min-width: 0; }
.soon { margin: 0; color: var(--sk-ink3); font-size: 13px; }
@media (max-width: 760px) {
  .head { grid-template-columns: 1fr; padding: 10px 12px 4px; }
  .who { gap: 4px 10px; }
  .acts { justify-content: space-between; }
  .body { padding: 10px 12px 12px; }
}
</style>
