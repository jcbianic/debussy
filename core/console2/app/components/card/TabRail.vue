<script setup lang="ts">
// Le rail des onglets de la page d'une carte (variante D) : la liste verticale des groupes (colonne de lignes de 28 px, bande défilante sous 1050 px),
// sans rien savoir de la donnée. Une barre d'accent à gauche de la ligne marque l'onglet actif ; les signes d'état et le nombre sont à droite.
// La page dit quels onglets existent, lequel est actif, ce que chacun signale ; le rail dit comment ça se lit et se manœuvre.
// ARIA : un seul `tablist`, qui contient des `group` (nommés par leur titre) qui contiennent les `tab`. L'en-tête du groupe replié
// (Observabilité) est un vrai <button aria-expanded aria-controls> dans son groupe : un bouton n'est pas un enfant permis d'un
// tablist (ARIA 1.2), mais c'est le moindre mal, car l'en-tête doit rester atteignable à la souris, au Tab et aux lecteurs d'écran
// à l'endroit où il se lit. Les phrases d'état (chargement, erreur, « à venir ») viennent par le slot, HORS du tablist.
import { groupOpen, groupSummary, keyTarget, marksOf, navTabs, stripScrollLeft, tabTitle, toggleLocked, unitFor, type CardTabGroup, type CardTabId, type TabState } from "~/utils/cardTabs";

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
// Sous 1050 px la liste des onglets est une bande horizontale : l'onglet actif y est ramené en vue à l'arrivée et à chaque changement. Le défilement est calculé
// sur la bande seule (`stripScrollLeft`), jamais par `scrollIntoView`, qui ferait défiler aussi la page quand la bande est hors écran.
const stripEl = ref<HTMLElement | null>(null);
function showActive() {
  const rail = stripEl.value, el = tabEls.value[props.active];
  if (!rail || !el || rail.scrollWidth <= rail.clientWidth + 1) return;   // colonne verticale : rien à faire
  const pad = parseFloat(getComputedStyle(rail).scrollPaddingLeft) || 0;
  const left = el.getBoundingClientRect().left - rail.getBoundingClientRect().left + rail.scrollLeft;
  const to = stripScrollLeft(rail.scrollLeft, rail.clientWidth, left, el.offsetWidth, pad);
  if (to !== rail.scrollLeft) rail.scrollTo({ left: to, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
}
onMounted(showActive);
watch(() => props.active, () => nextTick(showActive));

// Groupe ouvert seulement parce que l'onglet actif y est : l'en-tête ne peut rien changer, il le dit (aria-disabled) et ne bouge pas.
const locked = (g: CardTabGroup) => toggleLocked(g, props.active);
function onToggle(g: CardTabGroup) {
  if (locked(g)) return;
  emit("toggle", g.name, !open(g));
}

const marks = (id: string) => marksOf(props.states[id] ?? {});
const unit = (id: string) => unitFor(id as CardTabId, props.counts[id] ?? 0);
</script>

<template>
  <div class="rail">
    <div ref="stripEl" class="tabs" role="tablist" :aria-label="L.card.content" aria-orientation="vertical">
      <div v-for="(g, gi) in groups" :key="g.name" class="grp" :class="{ coll: g.collapsible && !open(g) }" role="group" :aria-labelledby="`gname-${gi}`">
        <button v-if="g.collapsible" type="button" class="gname gtoggle" :class="{ locked: locked(g) }" :aria-expanded="open(g)" :aria-disabled="locked(g) || undefined" :aria-controls="`tabs-${gi}`" @click="onToggle(g)">
          <span class="gn"><span v-if="g.pip" class="pip" :style="{ background: stepTint(g.pip) }" aria-hidden="true" /><span :id="`gname-${gi}`">{{ g.name }}</span></span>
          <span v-if="!open(g)" class="gs">{{ groupSummary(g.tabs.length) }}</span>
          <span class="chev" aria-hidden="true"><UIcon name="i-lucide-chevron-right" class="size-3" /></span>
        </button>
        <span v-else class="gname"><span class="gn"><span v-if="g.pip" class="pip" :style="{ background: stepTint(g.pip) }" aria-hidden="true" /><span :id="`gname-${gi}`">{{ g.name }}</span></span></span>
        <div v-show="open(g)" :id="`tabs-${gi}`" class="gtabs">
          <button
            v-for="t in g.tabs" :id="`tab-${t.id}`" :key="t.id" :ref="(el) => { if (el) tabEls[t.id] = el as HTMLElement }" type="button" role="tab"
            :aria-selected="active === t.id" :aria-controls="`panel-${t.id}`" :tabindex="active === t.id ? 0 : -1" class="tab" :data-empty="isEmpty(t.id) || undefined"
            :title="tabTitle(labelOf(t), counts[t.id], unit(t.id), marks(t.id))"
            @click="emit('select', t.id)" @keydown="onKey($event, t.id)"
          >
            <span class="tl">{{ labelOf(t) }}</span>
            <span class="mk">
              <template v-for="m in marks(t.id)" :key="m.kind">
                <span v-if="m.kind === 'draft'" class="dr num" role="img" :aria-label="m.label"><span class="dr-in" aria-hidden="true"><UIcon name="i-lucide-pencil" class="size-3" />{{ states[t.id]?.draft }}</span></span>
                <span v-else-if="m.kind === 'ring'" class="ring" role="img" :aria-label="m.label" />
                <span v-else-if="m.kind === 'fail'" class="fail" role="img" :aria-label="m.label"><UIcon name="i-lucide-x" class="size-3" aria-hidden="true" /></span>
                <span v-else-if="m.kind === 'warn'" class="wdot" role="img" :aria-label="m.label" />
                <span v-else class="dot" role="img" :aria-label="m.label" />
              </template>
            </span>
            <span class="nm num" :class="{ warn: states[t.id]?.countWarn }"><template v-if="counts[t.id]"><span aria-hidden="true">{{ counts[t.id] }}</span><span class="sr-only">{{ counts[t.id] }} {{ unit(t.id) }}</span></template></span>
          </button>
        </div>
      </div>
    </div>
    <slot />
  </div>
</template>

<style scoped>
/* Les jetons viennent du skin : rien n'est propre à ce composant, le sombre suit. */
.rail { position: sticky; top: 108px; max-height: calc(100dvh - 108px - var(--bar-h, 92px)); overflow-y: auto; display: flex; flex-direction: column; gap: 12px; padding: 4px 0 8px; }
.tabs { display: flex; flex-direction: column; }
.grp { display: flex; flex-direction: column; }
.gname { display: flex; align-items: center; gap: 8px; margin: 12px 0 3px; padding: 0 2px; width: 100%; border: 0; background: none; text-align: left; font: inherit; font-size: 10.5px; font-weight: 600; letter-spacing: .1em; text-transform: uppercase; color: var(--sk-ink3); }
.grp:first-child .gname { margin-top: 2px; }
.gname::after { content: ""; flex: 1; height: 1px; background: var(--sk-line); order: 1; }
.gn { display: inline-flex; align-items: center; gap: 7px; }
.gs { order: 2; font-weight: 500; letter-spacing: 0; font-size: 11px; font-variant-numeric: tabular-nums; }
.chev { order: 3; margin-left: -2px; display: inline-flex; transition: transform .12s; }
.gtoggle { cursor: pointer; }
.gtoggle:hover { color: var(--sk-ink); }
.gtoggle.locked { cursor: default; }
.gtoggle.locked:hover { color: var(--sk-ink3); }
.gtoggle.locked .chev { opacity: .35; }
.gtoggle[aria-expanded="true"] .chev { transform: rotate(90deg); }
.gtoggle:focus-visible, .tab:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: -2px; }
.gtabs { display: flex; flex-direction: column; }
.pip { width: 8px; height: 8px; border-radius: 99px; border: 1px solid var(--sk-line2); flex: none; display: inline-block; }
.tab { position: relative; display: grid; grid-template-columns: minmax(0, 1fr) auto auto; align-items: center; column-gap: 6px; height: 28px; padding: 0 8px 0 10px; border: 0; border-radius: var(--sk-radius); background: none; color: var(--sk-ink2); font: inherit; font-size: 13px; font-weight: 500; text-align: left; cursor: pointer; }
.tab:hover { color: var(--sk-ink); background: color-mix(in oklab, var(--sk-sunk) 55%, transparent); }
.tab[aria-selected="true"] { color: var(--sk-ink); font-weight: 650; }
.tab[aria-selected="true"]::before { content: ""; position: absolute; left: 0; top: 5px; bottom: 5px; width: 3px; border-radius: 3px; background: var(--sk-accent); }
.tl { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tab[data-empty] .tl { color: var(--sk-ink3); font-style: italic; }
.mk { display: inline-flex; align-items: center; gap: 6px; }
.nm { min-width: 20px; text-align: right; font-size: 12px; color: var(--sk-ink3); font-variant-numeric: tabular-nums; }
.tab[aria-selected="true"] .nm { color: var(--sk-ink); font-weight: 600; }
.tab[data-empty] .nm { opacity: .6; }
.nm.warn { color: var(--sk-warn); font-weight: 600; }
.dot { width: 8px; height: 8px; border-radius: 50%; background: var(--sk-human); box-shadow: 0 0 0 2px var(--sk-human-bg); flex: none; display: inline-block; }
.wdot { width: 8px; height: 8px; background: var(--sk-warn); transform: rotate(45deg); border-radius: 1px; flex: none; display: inline-block; margin: 0 1px; }
.ring { width: 10px; height: 10px; border-radius: 50%; border: 2px solid var(--sk-accent); border-top-color: transparent; animation: spin 1s linear infinite; flex: none; display: inline-block; }
@keyframes spin { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .ring { animation: none; } }
.fail { color: var(--sk-bad); flex: none; display: inline-flex; }
.dr { color: var(--sk-ink3); font-size: 11px; font-variant-numeric: tabular-nums; }
.dr-in { display: inline-flex; align-items: center; gap: 2px; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
/* Sous 1050 px : une bande horizontale, un groupe = son titre au-dessus de ses onglets (le groupe replié : une capsule), cibles de 44 px. */
@media (max-width: 1050px) {
  .rail { position: static; max-height: none; gap: 8px; padding: 0; }
  .tabs { flex-direction: row; align-items: flex-end; gap: 8px; overflow-x: auto; scrollbar-width: none; padding-bottom: 8px; scroll-padding: 0 16px; }
  .tabs::-webkit-scrollbar { display: none; }
  .grp { flex: none; }
  .gname, .grp:first-child .gname { margin: 0 0 3px; width: auto; min-height: 16px; white-space: nowrap; }
  .gname::after { display: none; }
  .gs { order: 0; }
  .chev { margin-left: 2px; }
  .gtoggle { min-height: 44px; margin: 0; padding: 0 10px; align-self: stretch; border: 1px dashed var(--sk-line2); border-radius: 5px; }
  .grp.coll { align-self: flex-end; }
  .gtabs { flex-direction: row; gap: 4px; }
  .tab { display: inline-flex; gap: 8px; height: 44px; padding: 0 11px 0 14px; border: 1px solid var(--sk-line); background: var(--sk-raised); border-radius: 5px; font-size: 13.5px; white-space: nowrap; }
  .tl { overflow: visible; }
  .nm { min-width: 0; }
  .mk:empty, .nm:empty { display: none; }
  .tab[aria-selected="true"] { background: var(--sk-sunk); }
  .tab[aria-selected="true"]::before { left: 4px; top: 8px; bottom: 8px; }
}
</style>
