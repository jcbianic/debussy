<script setup lang="ts">
// La fiche du Board Master sur le board (SUP-16, P1) : il tient tout le board (aucun filtre). Coupé (SUP_BM=off) ou sans son prompt, l'état
// vide le dit honnêtement d'abord ; puis son rapport, ce qu'il te dit, sa boîte (les non-lus, de qui) ; onglets Rapport · Sa boîte · Parler ·
// Post-mortem (ses synthèses bm-*, SUP-17).
import type { SupervisionView } from "../../../contract-guildery/supervision";
import { bmInbox, BM_TABS, type Tab } from "~/utils/supervisionBoard";
import { hhmmLocal } from "~/utils/cards";

const props = defineProps<{ view: SupervisionView; tab: Tab; now: number }>();
defineEmits<{ tab: [t: Tab]; clear: [] }>();
const bm = computed(() => props.view.boardMaster);
const note = computed(() => bmNote(bm.value));
const inbox = computed(() => bmInbox(props.view));
const cost = computed(() => { const c = props.view.costs.find((x) => x.family === "boardmaster"); return c ? costLine(c) : null; });
const received = computed(() => bm.value.threads.filter((m) => m.state !== "reply"));
const MODE = { off: "réveils coupés", dry: "réveils à blanc", on: "réveils actifs" } as const;
const LABEL: Record<string, string> = { rapport: "Rapport", boite: "Sa boîte", parler: "Parler", postmortem: "Post-mortem" };
const folded = ref(false);
// Au téléphone les onglets défilent : l'onglet choisi (celui de l'URL, Post-mortem d'un lien « couvert par ») est ramené en vue.
const tabsEl = ref<HTMLElement | null>(null);
function reveal() {
  const el = tabsEl.value?.querySelector<HTMLElement>('[aria-selected="true"]');
  if (tabsEl.value && el) tabsEl.value.scrollLeft = Math.max(0, el.offsetLeft - 12);
}
onMounted(reveal);
watch(() => props.tab, () => nextTick(reveal));
const { sending, send } = useSupervision({ poll: false });
const toast = useToast();
async function onSend(to: string, text: string, done: (ok: boolean, message: string) => void) {
  const r = await send(to, text);
  if (r.ok) { toast.add({ title: "Déposé pour le Board Master", description: "Il le lira à son prochain réveil.", color: "success", icon: "i-lucide-inbox" }); done(true, ""); }
  else done(false, r.error.message);
}
</script>

<template>
  <section class="panel" aria-label="Fiche du Board Master" data-testid="boardmaster-panel">
    <header class="head">
      <div class="who">
        <h2><UIcon name="i-lucide-crown" class="size-5" />Board Master</h2>
        <span class="pill" :data-state="bm.state">{{ bm.state === "absent" || bm.state === "off" ? "pas en service" : bmStateLabel(bm.state) }}</span>
        <span>Tient <b>tout le board</b></span>
        <span>Mode <span class="mode" :data-mode="bm.mode">{{ MODE[bm.mode] }} (SUP_BM={{ bm.mode }})</span></span>
        <span>{{ bm.failures }} échec{{ bm.failures > 1 ? "s" : "" }}</span>
        <span v-if="cost" class="cost">Coût du jour <span class="bar"><span :style="{ width: `${cost.pct}%` }" /></span><b class="mono">{{ cost.text }}</b></span>
      </div>
      <div class="links">
        <NuxtLink class="lnk" to="/control/supervision">Panneau de contrôle<UIcon name="i-lucide-arrow-right" class="size-3.5" /></NuxtLink>
        <UButton icon="i-lucide-x" label="Board complet" color="neutral" variant="outline" size="sm" @click="$emit('clear')" />
      </div>
    </header>
    <nav ref="tabsEl" class="tabs" role="tablist" aria-label="Onglets de la fiche">
      <button v-for="t in BM_TABS" :key="t" type="button" role="tab" :aria-selected="tab === t" @click="$emit('tab', t); folded = false">
        {{ LABEL[t] }}<span v-if="t === 'boite' && inbox.n" class="cnt num">{{ inbox.n }} non lu{{ inbox.n > 1 ? "s" : "" }}</span>
      </button>
      <button type="button" class="fold" :aria-expanded="!folded" @click="folded = !folded"><UIcon :name="folded ? 'i-lucide-chevron-down' : 'i-lucide-chevron-up'" class="size-4" />{{ folded ? "Déplier" : "Replier" }}</button>
    </nav>
    <div v-if="!folded" class="body" role="tabpanel">
      <p v-if="note" class="empty" role="note"><UIcon name="i-lucide-eye-off" class="size-4" /><span><b>Pas en service.</b> {{ note }} Personne ne regarde le board au-dessus des task-masters : ce qui suit est ce qu'il a laissé, ou ce qu'on lui a laissé.</span></p>
      <dl v-if="tab === 'rapport'" class="facts">
        <dt>Rapport</dt><dd>{{ bm.report?.text ?? "Aucun rapport." }} <span v-if="bm.report?.at" class="num muted">{{ hhmmLocal(bm.report.at) }}</span></dd>
        <dt>Te dit</dt><dd><template v-if="bm.tellDirector.length">{{ bm.tellDirector[0]!.text }} <span class="num muted">{{ hhmmLocal(bm.tellDirector[0]!.at) }}</span></template><template v-else>Rien.</template></dd>
        <dt>Sa boîte</dt><dd>{{ inbox.text }}</dd>
      </dl>
      <template v-else-if="tab === 'boite'">
        <ControlSupervisionThread v-if="received.length" :messages="received" :now="now" />
        <p v-else class="muted">Sa boîte est vide.</p>
      </template>
      <SupervisorPostmortem v-else-if="tab === 'postmortem'" :view="view" id="boardmaster" />
      <div v-else class="talk">
        <ControlSupervisionThread v-if="bm.threads.length" :messages="bm.threads" :now="now" />
        <ControlSupervisionComposer key="boardmaster" :view="view" :sending="sending" initial-to="boardmaster" @send="onSend" />
      </div>
    </div>
  </section>
</template>

<style scoped>
.panel { border: 1px solid var(--sk-line); border-top: 3px solid var(--sk-accent); border-radius: var(--sk-radius); background: var(--sk-raised); min-width: 0; }
.head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px 16px; padding: 12px 16px 6px; }
.who { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 14px; font-size: 13px; color: var(--sk-ink2); min-width: 0; }
.who b { color: var(--sk-ink); }
h2 { display: inline-flex; align-items: center; gap: 8px; margin: 0; font: 600 18px var(--sk-font-ui); color: var(--sk-ink); }
.pill { padding: 1px 9px; border: 1px dashed var(--sk-line2); border-radius: 99px; font-size: 12px; font-weight: 600; }
.pill[data-state="down"] { border: 0; background: color-mix(in oklab, var(--sk-bad) 15%, transparent); color: var(--sk-bad); }
.pill[data-state="idle"], .pill[data-state="running"] { border-style: solid; }
.mode { padding: 1px 8px; border: 1px dashed var(--sk-line2); border-radius: 99px; color: var(--sk-ink); font-size: 12px; }
.cost { display: inline-flex; align-items: center; gap: 8px; }
.bar { width: 80px; height: 5px; border-radius: 99px; background: var(--sk-sunk); overflow: hidden; } .bar span { display: block; height: 100%; background: var(--sk-accent); }
.links { display: flex; align-items: center; gap: 12px; margin-left: auto; }
.lnk { display: inline-flex; align-items: center; gap: 4px; color: var(--sk-accent); font: 600 13px var(--sk-font-ui); text-decoration: none; white-space: nowrap; }
.tabs { position: relative; display: flex; gap: 4px; padding: 0 12px; border-bottom: 1px solid var(--sk-line); overflow-x: auto; }
.tabs [role="tab"] { display: inline-flex; align-items: center; gap: 6px; padding: 10px 10px 9px; border: 0; border-bottom: 2px solid transparent; background: none; color: var(--sk-ink2); font: 500 14px var(--sk-font-ui); cursor: pointer; white-space: nowrap; }
.tabs [role="tab"][aria-selected="true"] { border-bottom-color: var(--sk-accent); color: var(--sk-ink); font-weight: 600; }
.cnt { padding: 0 7px; border-radius: 99px; background: var(--sk-sunk); color: var(--sk-ink2); font: 600 11.5px var(--sk-font-mono); }
.fold { margin-left: auto; display: inline-flex; align-items: center; gap: 4px; border: 0; background: none; color: var(--sk-ink2); font: 500 13px var(--sk-font-ui); cursor: pointer; white-space: nowrap; }
.body { display: flex; flex-direction: column; gap: 10px; padding: 12px 16px 14px; font-size: 13px; }
.empty { display: flex; gap: 8px; margin: 0; padding: 8px 12px; border-radius: var(--sk-radius); background: var(--sk-sunk); color: var(--sk-ink2); }
.empty > :first-child { flex: none; margin-top: 2px; } .empty b { color: var(--sk-ink); }
.facts { display: grid; grid-template-columns: auto 1fr; gap: 4px 16px; margin: 0; }
.facts dt { color: var(--sk-ink2); } .facts dd { margin: 0; overflow-wrap: anywhere; }
.muted { color: var(--sk-ink3); margin: 0; }
.talk { display: flex; flex-direction: column; gap: 10px; }
@media (max-width: 760px) { .facts { grid-template-columns: 1fr; } .facts dd { margin-bottom: 6px; } .links { margin-left: 0; } }
</style>
