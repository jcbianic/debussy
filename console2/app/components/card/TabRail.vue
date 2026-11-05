<script setup lang="ts">
// Le rail des onglets de la page d'une carte (variante D) : la liste verticale des groupes, sans rien savoir de la donnée.
// La page dit quels onglets existent, lequel est actif, ce que chacun signale ; le rail dit comment ça se lit et se manœuvre.
// ARIA : un seul `tablist`, qui contient des `group` (nommés par leur titre) qui contiennent les `tab`. L'en-tête du groupe replié
// (Observabilité) est un vrai <button aria-expanded aria-controls> dans son groupe : un bouton n'est pas un enfant permis d'un
// tablist (ARIA 1.2), mais c'est le moindre mal, car l'en-tête doit rester atteignable à la souris, au Tab et aux lecteurs d'écran
// à l'endroit où il se lit. Les phrases d'état (chargement, erreur, « à venir ») viennent par le slot, HORS du tablist.
import { groupOpen, groupSummary, keyTarget, marksOf, navTabs, tabTitle, unitFor, type CardTabGroup, type CardTabId, type TabState } from "~/utils/cardTabs";

const props = defineProps<{
  groups: CardTabGroup[];                                // les groupes visibles, déjà réduits à leurs onglets
  active: string;                                        // l'id de l'onglet actif
  counts: Partial<Record<string, number | string>>;     // le nombre affiché par onglet (absent ou 0 : aucun)
  states: Partial<Record<string, TabState>>;             // ce que chaque onglet signale (brouillons, run, points, alerte)
  labelOf: (t: { id: CardTabId; label: string }) => string;
  isEmpty: (id: string) => boolean;                      // onglet sans contenu : atténué
  manualOpen: boolean;                                   // le groupe replié a été ouvert d'un clic
}>();
const emit = defineEmits<{
  select: [id: string];                                  // clic sur un onglet
  move: [id: string];                                    // flèche, Début, Fin : l'onglet visé, sans défilement de la page
  toggle: [name: string, open: boolean];                 // l'en-tête d'un groupe replié : l'état d'ouverture demandé
}>();

const open = (g: CardTabGroup) => groupOpen(g, props.active, props.manualOpen);
const NAV = computed(() => navTabs(props.groups, props.active, props.manualOpen));
const tabEls = ref<Record<string, HTMLElement>>({});
const focusTab = (id: string) => nextTick(() => tabEls.value[id]?.focus());
function onKey(e: KeyboardEvent, id: string) {
  const to = keyTarget(e.key, NAV.value.indexOf(id as CardTabId), NAV.value.length);
  if (to === undefined) return;
  e.preventDefault();
  const next = NAV.value[to]!;
  emit("move", next);
  focusTab(next);
}
// La page peut redonner le focus à l'onglet actif (après un clavier qui a changé de vue).
defineExpose({ focusTab });

const marks = (id: string) => marksOf(props.states[id] ?? {});
const unit = (id: string) => unitFor(id as CardTabId, props.counts[id] ?? 0);
</script>

<template>
  <div class="rail">
    <div class="tabs" role="tablist" :aria-label="L.card.content" aria-orientation="vertical">
      <div v-for="(g, gi) in groups" :key="g.name" class="grp" role="group" :aria-labelledby="`gname-${gi}`">
        <button v-if="g.collapsible" type="button" class="gname gtoggle" :aria-expanded="open(g)" :aria-controls="`tabs-${gi}`" @click="emit('toggle', g.name, !open(g))">
          <span :id="`gname-${gi}`">{{ g.name }}</span><template v-if="!open(g)"> · {{ groupSummary(g.tabs.length) }} <span aria-hidden="true">›</span></template>
        </button>
        <span v-else class="gname"><span v-if="g.pip" class="pip" :style="{ background: stepTint(g.pip) }" aria-hidden="true" /><span :id="`gname-${gi}`">{{ g.name }}</span></span>
        <div v-show="open(g)" :id="`tabs-${gi}`" class="gtabs">
          <button
            v-for="t in g.tabs" :id="`tab-${t.id}`" :key="t.id" :ref="(el) => { if (el) tabEls[t.id] = el as HTMLElement }" type="button" role="tab"
            :aria-selected="active === t.id" :aria-controls="`panel-${t.id}`" :tabindex="active === t.id ? 0 : -1" class="tab" :data-empty="isEmpty(t.id) || undefined"
            :title="tabTitle(labelOf(t), counts[t.id], unit(t.id), marks(t.id))"
            @click="emit('select', t.id)" @keydown="onKey($event, t.id)"
          >
            <span class="tl">{{ labelOf(t) }}</span>
            <template v-for="m in marks(t.id)" :key="m.kind">
              <span v-if="m.kind === 'draft'" class="cnt draft num" role="img" :aria-label="m.label"><span aria-hidden="true">{{ states[t.id]?.draft }} <UIcon name="i-lucide-message-square-text" class="size-3" /></span></span>
              <span v-else-if="m.kind === 'ring'" class="ring" role="img" :aria-label="m.label" />
              <span v-else-if="m.kind === 'fail'" class="fail" role="img" :aria-label="m.label"><UIcon name="i-lucide-x" class="size-3.5" aria-hidden="true" /></span>
              <span v-else class="dot" :class="{ warn: m.kind === 'warn' }" role="img" :aria-label="m.label" />
            </template>
            <span v-if="counts[t.id]" class="cnt num" :class="{ warn: states[t.id]?.countWarn }" :title="`${counts[t.id]} ${unit(t.id)}`.trim()"><span aria-hidden="true">{{ counts[t.id] }}</span><span class="sr-only">{{ counts[t.id] }} {{ unit(t.id) }}</span></span>
          </button>
        </div>
      </div>
    </div>
    <slot />
  </div>
</template>

<style scoped>
.rail { position: sticky; top: 108px; max-height: calc(100dvh - 108px - var(--bar-h, 92px)); overflow-y: auto; display: flex; flex-direction: column; gap: 12px; padding: 4px 0 8px; }
.tabs { display: flex; flex-direction: column; gap: 12px; }
.grp { display: flex; flex-direction: column; gap: 2px; }
.gname { display: flex; align-items: center; gap: 7px; padding: 0 10px 4px; font-size: 12px; color: var(--sk-ink3); }
.gtabs { display: flex; flex-direction: column; gap: 2px; }
.gtoggle { border: 0; background: none; font: inherit; font-size: 12px; text-align: left; cursor: pointer; width: 100%; }
.gtoggle:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: -2px; border-radius: var(--sk-radius); }
.pip { width: 8px; height: 8px; border-radius: 99px; border: 1px solid var(--sk-line2); }
.tab { display: flex; align-items: center; gap: 8px; padding: 5px 10px; border: 0; border-radius: var(--sk-radius); background: none; color: var(--sk-ink2); font: inherit; font-size: 13.5px; font-weight: 500; cursor: pointer; text-align: left; }
.tl { flex: 1; }
.tab:hover { color: var(--sk-ink); background: color-mix(in oklab, var(--sk-sunk) 60%, transparent); }
.tab[aria-selected="true"] { color: var(--sk-ink); font-weight: 700; background: var(--sk-sunk); }
.tab:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: -2px; }
.cnt { position: relative; font-size: 11.5px; padding: 0 6px; border-radius: 99px; background: var(--sk-sunk); color: var(--sk-ink2); line-height: 1.6; display: inline-flex; align-items: center; gap: 3px; }
.tab[aria-selected="true"] .cnt { background: var(--sk-raised); }
.cnt.draft { background: var(--sk-human-bg); color: var(--sk-ink); }
.dot { width: 8px; height: 8px; border-radius: 99px; background: var(--sk-human); }
.tab[data-empty] .tl { color: var(--sk-ink3); }
.ring { width: 9px; height: 9px; border-radius: 99px; border: 2px solid var(--sk-accent); border-top-color: transparent; animation: spin 1s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
.fail { color: var(--sk-bad); display: inline-flex; }
.dot.warn { background: var(--sk-warn); }
.cnt.warn { background: var(--sk-warn); color: #fff; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
@media (max-width: 1050px) {
  .rail { position: static; flex-direction: row; gap: 4px 16px; overflow-x: auto; border-bottom: 1px solid var(--sk-line); }
  .tabs { flex-direction: row; gap: 4px 16px; }
  .grp { flex-direction: row; align-items: center; gap: 2px; flex: none; }
  .gname { padding: 0 4px 0 0; }
  .gtabs { flex-direction: row; }
  .gtoggle { width: auto; }
}
</style>
