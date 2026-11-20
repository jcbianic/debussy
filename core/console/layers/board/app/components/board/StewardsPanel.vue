<script setup lang="ts">
// The panel of what watches a board, the same slide-over as its Steward's (480 px, full screen on a phone, closed by Escape). A task steward or
// a stage steward (the archivist's included): its context and title, its status, what it does (a sentence turned by utils/boardStewards.ts
// from its fields), its holders and their shares, a banner (at work: its live session; not yet born); four tabs (Aperçu, Cartes, Sessions,
// Brief), and, at the foot, « Converser » on the session of its first holder. A routine opens it with no tab: BoardRoutines reduced to it, with
// its actions, then the brief of its card. Presenter: the page reads and acts; the brick decides who is in charge, which card is next, when.
import type { BoardStewardCard, BoardStewardState, BoardStewardsTab } from "../../utils/boardStewards";
import type { BoardRoutine } from "../../utils/boards";

const props = defineProps<{
  board: { id: string; name: string }; entry: BoardStewardState | undefined; routine: BoardRoutine | undefined; stateLabel: string;
  tab: BoardStewardsTab; highlight: number; now: number; busy: boolean; failure: string;
}>();
const open = defineModel<boolean>("open", { required: true });
defineEmits<{ tab: [tab: BoardStewardsTab]; talk: []; ask: []; run: [id: string]; switch: [id: string, on: boolean] }>();

const m = computed(() => props.entry);
const title = computed(() => {
  if (props.routine) return props.routine.routine.label;
  if (!m.value) return "";
  if (m.value.kind === "task") return "Task Steward";
  return `${m.value.archiving ? "Archiviste" : "Stage Steward"} · ${props.stateLabel}`;
});
const context = computed(() => {
  if (props.routine) return `Board ${props.board.name} · routine, une cadence du board`;
  if (!m.value) return "";
  return m.value.kind === "task" ? `Board ${props.board.name} · gardien de cartes` : `État « ${props.stateLabel} » · maître d'étape`;
});
const tabs = computed(() => [
  { id: "overview" as const, label: "Aperçu" },
  { id: "cards" as const, label: `Cartes ${m.value?.cards.length ?? 0}` },
  { id: "sessions" as const, label: `Sessions ${m.value?.agents.length ?? 0}` },
  { id: "brief" as const, label: "Brief" },
]);
const live = computed(() => m.value?.agents.find((a) => a.current && isOngoing(a.current.status))?.current ?? null);
const first = computed(() => m.value?.agents[0]?.current ?? null);
const told = computed(() => m.value?.cards.filter((c) => c.told) ?? []);
const due = computed(() => m.value?.cards.filter((c) => !c.told) ?? []);
const since = (c: BoardStewardCard) => `${m.value?.kind === "task" ? "arrêtée depuis" : "dans l'état depuis"} ${lasting((props.now - Date.parse(c.since)) / 1000)}`;
const facts = computed(() => {
  if (!m.value) return [];
  const e = m.value;
  const trigger = e.kind === "task"
    ? [{ label: "Déclencheur", value: "Une carte arrêtée" }, { label: "Seuil · pool", value: `${boardMinutesText(e.stalled)} · ${e.pool} ${e.pool > 1 ? "cartes" : "carte"}` }]
    : [{ label: "Déclencheur", value: e.after ? `Après ${boardMinutesText(e.after)} dans l'état` : "Entrée dans l'état" }, { label: "État", value: props.stateLabel }];
  return [...trigger, { label: "Statut", value: BOARD_STEWARD_STATUS[e.status] ?? e.status }, { label: "Prochaine échéance", value: boardStewardNext(e, props.now) }, { label: "En charge", value: String(e.in_charge) }];
});
</script>

<template>
  <USlideover v-model:open="open" :title="title" :description="context" :ui="{ content: 'stewards-panel', body: 'stewards-panel__body' }">
    <template v-if="m" #body>
      <header class="stewards-panel__head">
        <BasePill :data-status="m.status" data-test="stewards-status"><span class="steward-dot" :data-status="m.status" />{{ BOARD_STEWARD_STATUS[m.status] }}</BasePill>
        <p class="stewards-panel__does" data-test="stewards-does">{{ boardStewardDoes(m, stateLabel) }}</p>
        <ul class="stewards-panel__holders" data-test="stewards-holders">
          <li v-for="h in m.post.agents" :key="h.agent"><b>{{ h.agent }}</b><small class="num">{{ h.share }} %</small></li>
        </ul>
        <p v-if="m.status === 'off'" class="stewards-panel__banner" data-kind="off" data-test="board-stewards-off"><UIcon name="i-lucide-pause" class="icon-s" />{{ boardOffBanner(m) }}</p>
        <p v-if="live" class="stewards-panel__banner" data-kind="running" data-test="stewards-banner"><UIcon name="i-lucide-clock" class="icon-s" />Au travail : <SessionLink :session="live" /></p>
        <p v-else-if="m.status === 'unborn'" class="stewards-panel__banner" data-kind="unborn" data-test="stewards-banner"><UIcon name="i-lucide-info" class="icon-s" />Pas encore né : la première carte qui lui sera dite le fera naître.</p>
      </header>
      <BaseSegmented :model-value="tab" :options="tabs" label="Onglets du steward" data-test="stewards-tabs" @update:model-value="$emit('tab', $event)" />
      <div v-if="tab === 'overview'" class="stewards-panel__facts" data-test="stewards-overview">
        <div v-for="f in facts" :key="f.label" class="stewards-panel__fact"><span class="stewards-panel__label">{{ f.label }}</span><b>{{ f.value }}</b></div>
      </div>
      <div v-else-if="tab === 'cards'" class="stewards-panel__cards">
        <template v-for="group in [{ id: 'told', title: 'Dites', cards: told }, { id: 'due', title: 'À dire', cards: due }]" :key="group.id">
          <h3 class="stewards-panel__label">{{ group.title }}</h3>
          <ul class="stewards-panel__list" :data-test="`stewards-${group.id}`">
            <li v-for="c in group.cards" :key="c.card" :data-next="c.card === m.next_card || undefined" :data-lit="c.card === highlight || undefined">
              <NuxtLink :to="boardCardPath(board.id, c.card)" class="board-link num">n° {{ c.card }}</NuxtLink>
              <span class="stewards-panel__what">{{ c.title }}<small>{{ since(c) }}<template v-if="c.kept_by"> · gardée par {{ c.kept_by }}</template></small></span>
              <span class="stewards-panel__told" :data-told="c.told">{{ c.told ? "dite" : "pas encore dite" }}</span>
              <BasePill v-if="c.card === m.next_card && !c.told" tone="active" outline>{{ boardStewardNext(m, now) }}</BasePill>
            </li>
            <li v-if="!group.cards.length" class="stewards-panel__none">Aucune carte.</li>
          </ul>
        </template>
      </div>
      <ul v-else-if="tab === 'sessions'" class="stewards-panel__list" data-test="stewards-sessions">
        <li v-for="a in m.agents" :key="a.id">
          <span class="stewards-panel__what"><b>{{ a.name }}</b><small>{{ a.title }}</small></span>
          <SessionLink v-if="a.current" :session="a.current" />
          <span v-if="a.current" class="stewards-panel__told">{{ a.current.status }}</span>
        </li>
        <li v-if="!m.agents.length" class="stewards-panel__none">Aucune session : aucun agent n'est né à ce poste.</li>
      </ul>
      <div v-else class="stewards-panel__brief">
        <pre class="stewards-panel__pre" data-test="stewards-brief">{{ m.brief }}</pre>
        <p>Le fichier du board s'écrit par son steward. <button type="button" class="board-link" data-test="stewards-ask" @click="$emit('ask')">Demander un changement au steward</button></p>
      </div>
    </template>
    <template v-else-if="routine" #body>
      <BoardRoutines :board="board.id" :routines="[routine]" :now="now" :busy="busy" :failure="failure" @run="$emit('run', $event)" @switch="(id, on) => $emit('switch', id, on)" />
      <h3 class="stewards-panel__label">Brief de sa carte</h3>
      <pre class="stewards-panel__pre" data-test="stewards-brief">{{ routine.routine.brief }}</pre>
    </template>
    <template v-if="m" #footer>
      <div class="stewards-panel__foot">
        <UButton :label="m.status === 'off' ? 'Reprendre' : 'Suspendre'" :icon="m.status === 'off' ? 'i-lucide-play' : 'i-lucide-pause'" color="neutral" variant="outline" :loading="busy" data-test="board-stewards-switch" @click="$emit('switch', m.id, m.status === 'off')" />
        <BaseTalkButton v-if="first" :name="first.name" labelled @talk="$emit('talk')" />
      </div>
      <p class="stewards-panel__note" data-test="board-stewards-switch-note">Suspendre vaut pour tout le poste (tous ses task stewards), sur cette machine ; le fichier du board ne change pas.</p>
      <p v-if="failure" class="stewards-panel__note" role="alert">{{ failure }}</p>
    </template>
  </USlideover>
</template>
