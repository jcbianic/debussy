<script setup lang="ts">
// Une colonne du board : une ou plusieurs étapes empilées. Avec « par sujet », chaque étape se range en groupes, les
// cartes d'un groupe en lignes (le nom d'abord, l'identifiant dans le détail). Les colonnes restent celles du board.
import type { Card, Step } from "~/data/types";
import { lanesOf, NO_SUBJECT, phaseLanesOf, splitRecent } from "~/utils/boardModel";
import { VERDICT_STEPS } from "~/utils/home";
import { boardContext } from "~/utils/newTask";
import { columnFamilies, TERMINAL_STEPS } from "~/utils/family";
// `collapsed` : une étape vide sous le filtre d'un superviseur (SUP-16), repliée à son titre ; `dimmed` : les cartes grisées par ce filtre.
const props = defineProps<{ sections: { step: Step; cards: Card[]; collapsed?: boolean }[]; bySubject?: boolean; dimmed?: Set<string>; all?: Card[] }>();
const dim = (c: Card) => props.dimmed?.has(c.task) || undefined;
const { isLive: live } = useBoardLive();
const route = useRoute();

// Fermé se range toujours par sujet (vingt cartes sans rangement ne se lisent pas) ; Livré a sa propre mise en page (récentes à plat, archive par sujet) ; le reste, sur demande.
// Chaque section a son propre réglage (le bouton de son en-tête), mémorisé dans ce navigateur ; le bouton « Par sujet » de la page les remet tous à zéro.
const SECTIONS = "debussy-board-sections";
const override = ref<Record<string, boolean>>({});
const grouped = (step: Step) => override.value[step.id] ?? (props.bySubject || step.id === "closed");
function setGrouped(step: Step) {
  override.value = { ...override.value, [step.id]: !grouped(step) };
  try { localStorage.setItem(SECTIONS, JSON.stringify(override.value)); } catch { /* stockage indisponible */ }
}
watch(() => props.bySubject, () => { override.value = {}; try { localStorage.removeItem(SECTIONS); } catch { /* idem */ } });
const isTerminal = (id: string) => TERMINAL_STEPS.includes(id);
// Sur le board Self, Construction se lit par phase par défaut ; « Par sujet » (ou le bouton de la section) rend les sujets, le même bouton ramène aux phases.
const byPhase = (step: Step) => step.id === "building" && route.params.kind === "self" && !grouped(step);
// Un groupe s'ouvre seul quand il a de quoi regarder (une carte à toi, une session qui tourne) ; les terminées restent fermées.
// Ouvert ou fermé, par groupe : mémorisé dans ce navigateur (localStorage), lu après le montage pour ne pas fausser l'hydratation.
const STORE = "debussy-board-groups";
const open = ref<Record<string, boolean>>({});
onMounted(() => { try { override.value = JSON.parse(localStorage.getItem(SECTIONS) ?? "{}"); } catch { /* idem */ } try { open.value = JSON.parse(localStorage.getItem(STORE) ?? "{}"); } catch { /* stockage absent ou illisible : les réglages par défaut */ } });
function toggle(step: Step, g: { subject: string; cards: Card[] }) {
  open.value = { ...open.value, [key(step, g.subject)]: !isOpen(step, g) };
  try { localStorage.setItem(STORE, JSON.stringify(open.value)); } catch { /* idem */ }
}
// Les groupes de phase ont leur préfixe : une phase ne se confond jamais avec un sujet qui porterait le même nom (« Conception », « Autres »).
const key = (step: Step, subject: string) => (byPhase(step) ? `${step.id}:phase:${subject}` : `${step.id}:${subject}`);
const groups = (s: { step: Step; cards: Card[] }) => (byPhase(s.step) ? phaseLanesOf(s.cards) : lanesOf(s.cards, (c) => live(c.task), (c) => isTerminal(c.step)));
const isOpen = (step: Step, g: { subject: string; cards: Card[] }) => open.value[key(step, g.subject)] ?? (!isTerminal(step.id) || g.cards.length <= 2);
const liveIn = (g: { cards: Card[] }) => g.cards.filter((c) => live(c.task)).length;
// Cadrage est l'entrée du flux : un « + » dans son en-tête ouvre la modale NewTask (même droit que le FAB et ⌘J), sur le contexte du board.
const { openNewTask } = useOverlays();
const { gw, context } = useConsole();
const addHere = () => openNewTask({ from: "board", context: boardContext(String(route.params.kind), context.value) });
const canAdd = (step: Step) => step.id === "framing" && gw.can("problem");
// Livré : les 12 dernières à plat, le reste sous une archive repliable (fermée par défaut, mémorisée comme les groupes).
const ARCHIVE = "debussy-board-archive";
const archiveOpen = ref(false);
onMounted(() => { try { archiveOpen.value = localStorage.getItem(ARCHIVE) === "1"; } catch { /* idem */ } });
function toggleArchive() {
  archiveOpen.value = !archiveOpen.value;
  try { localStorage.setItem(ARCHIVE, archiveOpen.value ? "1" : "0"); } catch { /* idem */ }
}
// Les cartes découpées : la mère et ses enfants de la colonne dans un halo au-dessus, le reste dans la mise en page de la colonne (un enfant ne s'affiche jamais deux fois).
// `all` : toutes les cartes du board, pour retrouver la mère d'un enfant d'une autre colonne. Une colonne terminée n'a pas de halo (columnFamilies).
const split = (s: { step: Step; cards: Card[] }) => columnFamilies(s.cards, props.all ?? s.cards, isTerminal(s.step.id));
const blocks = computed(() => Object.fromEntries(props.sections.map((s) => [s.step.id, split(s)])));
const delivered = computed(() => splitRecent(blocks.value.delivered?.rest ?? []));
const first = computed(() => props.sections[0]!.step);
</script>

<template>
  <section class="col" :data-step="first.id" :data-stack="sections.length > 1 || undefined" :aria-label="sections.map((s) => s.step.label).join(' et ')">
    <section v-for="s in sections" :key="s.step.id" class="sec" :data-step="s.step.id" :data-emphasis="VERDICT_STEPS.includes(s.step.id) || undefined" :data-collapsed="s.collapsed || undefined" :aria-labelledby="`col-${s.step.id}`">
      <header class="head" :data-add="canAdd(s.step) || undefined">
        <h2 :id="`col-${s.step.id}`">{{ s.step.label }}</h2>
        <span class="count num">{{ s.cards.length }}</span>
        <UTooltip v-if="s.cards.length > 2 && s.step.id !== 'delivered'" :text="grouped(s.step) ? L.board.ungroup : s.step.id === 'building' && route.params.kind === 'self' ? L.board.groupPhase : L.board.group">
          <button type="button" class="grp" :aria-pressed="grouped(s.step)" :aria-label="L.board.groupStep(s.step.label)" @click="setGrouped(s.step)"><UIcon name="i-lucide-layers" class="size-4" /></button>
        </UTooltip>
        <UTooltip v-if="canAdd(s.step)" :text="L.board.newTask" :kbds="['meta', 'J']">
          <button type="button" class="add" :aria-label="L.board.newTask" @click="addHere"><UIcon name="i-lucide-plus" class="size-4" /></button>
        </UTooltip>
        <p v-if="sections.length === 1 && !s.collapsed" class="hint">{{ s.step.hint }}</p>
      </header>

      <div v-if="!s.collapsed && blocks[s.step.id]!.families.length" class="fams">
        <FamilyTile v-for="f in blocks[s.step.id]!.families" :key="f.mother.task" :family="f" :dimmed="dimmed" />
      </div>

      <template v-if="s.collapsed"></template>
      <div v-else-if="s.step.id === 'delivered'" class="groups">
        <h3 class="sub">{{ L.board.deliveredRecently }}</h3>
        <ul class="list" role="list">
          <li v-for="c in delivered.recent" :key="c.task"><CardTile :card="c" inline :dim="dim(c)" /></li>
          <li v-if="!s.cards.length" class="empty">{{ L.board.noCard }}</li>
        </ul>
        <section v-if="delivered.archive.length" class="grpbox">
          <button type="button" class="gh" :aria-expanded="archiveOpen" @click="toggleArchive">
            <UIcon :name="archiveOpen ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" class="size-4" />
            <b>{{ L.board.archive }}</b><span class="n num">({{ delivered.archive.length }})</span>
          </button>
          <div v-if="archiveOpen" class="groups arch">
            <section v-for="g in groups({ step: s.step, cards: delivered.archive })" :key="g.subject" class="grpbox">
              <button type="button" class="gh" :aria-expanded="isOpen(s.step, g)" :title="g.inferred && g.subject !== NO_SUBJECT ? L.board.subjectInferred : undefined" @click="toggle(s.step, g)">
                <UIcon :name="isOpen(s.step, g) ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" class="size-4" />
                <b>{{ g.subject }}</b><span class="n num">{{ g.cards.length }}</span>
                <span v-if="!isOpen(s.step, g)" class="ids">{{ g.cards.slice(0, 2).map((c) => c.title).join(" · ") }}</span>
              </button>
              <ul v-if="isOpen(s.step, g)" class="list rows" role="list"><li v-for="c in g.cards" :key="c.task"><CardTile :card="c" inline :dim="dim(c)" /></li></ul>
            </section>
          </div>
        </section>
      </div>

      <ul v-else-if="!grouped(s.step) && !byPhase(s.step)" class="list" role="list">
        <li v-for="c in blocks[s.step.id]!.rest" :key="c.task"><CardTile :card="c" :inline="isTerminal(s.step.id)" :dim="dim(c)" /></li>
        <li v-if="!s.cards.length" class="empty">{{ L.board.noCard }}</li>
      </ul>

      <div v-else class="groups">
        <section v-for="g in groups({ step: s.step, cards: blocks[s.step.id]!.rest })" :key="g.subject" class="grpbox" :data-live="liveIn(g) || undefined">
          <button type="button" class="gh" :aria-expanded="isOpen(s.step, g)" :title="g.inferred && g.subject !== NO_SUBJECT && !byPhase(s.step) ? L.board.subjectInferred : undefined" @click="toggle(s.step, g)">
            <UIcon :name="isOpen(s.step, g) ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" class="size-4" />
            <b>{{ g.subject }}</b><span class="n num">{{ g.cards.length }}</span>
            <span v-if="liveIn(g)" class="gl num"><span class="led" />{{ liveIn(g) }}</span>
            <span v-if="!isOpen(s.step, g)" class="ids">{{ g.cards.slice(0, 2).map((c) => c.title).join(" · ") }}</span>
          </button>
          <ul v-if="isOpen(s.step, g)" class="list rows" role="list"><li v-for="c in g.cards" :key="c.task"><CardTile :card="c" inline :dim="dim(c)" /></li></ul>
        </section>
        <p v-if="!s.cards.length" class="empty">{{ L.board.noCard }}</p>
      </div>
    </section>
  </section>
</template>

<style scoped>
.col { display: flex; flex-direction: column; gap: 18px; min-width: 250px; flex: 1 1 250px; }
.sec { display: flex; flex-direction: column; min-width: 0; }
.head { display: grid; grid-template-columns: 1fr auto auto; align-items: center; gap: 0 8px; padding: 0 2px 10px; }
.head h2 { margin: 0; font: 600 12px/1 var(--sk-font-mono); letter-spacing: .09em; text-transform: uppercase; color: var(--sk-ink2); }
.grp { display: grid; place-items: center; width: 26px; height: 26px; margin: -4px -4px -4px 0; border: 0; border-radius: var(--sk-radius); background: none; color: var(--sk-ink3); cursor: pointer; }
.grp:hover { background: color-mix(in oklab, var(--sk-ink) 8%, transparent); color: var(--sk-ink); } .grp[aria-pressed="true"] { color: var(--sk-accent); background: color-mix(in oklab, var(--sk-accent) 12%, transparent); }
.head[data-add] { grid-template-columns: 1fr auto auto auto; }
.sec[data-collapsed] .head { padding-bottom: 2px; opacity: .7; }
.add { display: grid; place-items: center; width: 26px; height: 26px; margin: -4px -4px -4px 0; border: 0; border-radius: var(--sk-radius); background: none; color: var(--sk-ink3); cursor: pointer; }
.add:hover { background: color-mix(in oklab, var(--sk-accent) 12%, transparent); color: var(--sk-accent); }
.count { font: 600 12px var(--sk-font-mono); color: var(--sk-ink3); }
.hint { grid-column: 1 / -1; margin: 5px 0 0; font-size: 12px; color: var(--sk-ink3); }
.list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; }
.empty { padding: 12px 4px; font-size: 12.5px; color: var(--sk-ink3); margin: 0; }
.sub { margin: 0; font: 600 11.5px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); }
.arch { margin-top: 6px; }
.fams { display: flex; flex-direction: column; gap: 6px; margin-bottom: 12px; } .fams:last-child, .fams:has(+ :empty) { margin-bottom: 0; }
.groups { display: flex; flex-direction: column; gap: 6px; }
.gh { display: flex; align-items: center; gap: 6px; width: 100%; padding: 6px 8px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: var(--sk-raised); color: var(--sk-ink); font: 13px var(--sk-font-ui); text-align: left; cursor: pointer; }
.gh:hover { border-color: var(--sk-line2); } .gh b { font-weight: 600; white-space: nowrap; }
.n { color: var(--sk-ink3); font: 600 11.5px var(--sk-font-mono); }
.gl { display: inline-flex; align-items: center; gap: 4px; color: var(--sk-ok); font: 600 11.5px var(--sk-font-mono); }
.led { width: 6px; height: 6px; border-radius: 99px; background: var(--sk-ok); animation: breathe 2s ease-in-out infinite; } @keyframes breathe { 50% { opacity: .35; } }
.ids { margin-left: auto; font-size: 11.5px; color: var(--sk-ink3); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.grpbox[data-live] .gh { border-color: color-mix(in oklab, var(--sk-ok) 55%, var(--sk-line)); }
.grpbox .list { margin-top: 4px; gap: 2px; }

html[data-skin="strip"] .col { padding: 10px; background: var(--sk-sunk); border-radius: var(--sk-radius); }
html[data-skin="strip"] .list { gap: 6px; } html[data-skin="strip"] .list.rows { gap: 3px; }
html[data-skin="strip"] .sec + .sec:not([data-emphasis]) { padding-top: 14px; border-top: 1px dashed var(--sk-line2); }
html[data-skin="strip"] .sec[data-emphasis] { margin: 0 -4px; padding: 8px 8px 10px; outline: 2px solid var(--sk-human); outline-offset: -2px; border-radius: var(--sk-radius); background: color-mix(in oklab, var(--sk-human-bg) 55%, var(--sk-sunk)); }
html[data-skin="strip"] .sec[data-emphasis] h2 { color: var(--sk-human); }

html[data-skin="partition"] .col { min-width: 262px; padding: 0 16px; border-left: 1px solid var(--sk-line2); }
html[data-skin="partition"] .col:first-child { border-left: 0; padding-left: 4px; }
html[data-skin="partition"] .head h2 { font: italic 500 17px/1.1 var(--sk-font-display); letter-spacing: 0; text-transform: none; color: var(--sk-ink); }
html[data-skin="strip"] .add { border: 1px solid var(--sk-line2); background: var(--sk-raised); }
html[data-skin="partition"] .add { border-radius: 99px; }
html[data-skin="partition"] .sec[data-emphasis] h2 { color: var(--sk-human); }
html[data-skin="partition"] .sec[data-emphasis] { background: linear-gradient(180deg, color-mix(in oklab, var(--sk-human) 7%, transparent), transparent 70%); }
html[data-skin="partition"] .gh { border: 0; border-top: 1px solid var(--sk-line); border-radius: 0; background: transparent; }
</style>
