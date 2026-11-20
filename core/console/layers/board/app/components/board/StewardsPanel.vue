<script setup lang="ts">
// The panel of what watches a board, the same slide-over as its Steward's (480 px, full screen on a phone, closed by Escape). A task steward or a
// stage steward (the archivist's included), with no tab, read from top to bottom: who it is, its status, what it has cost; « Maintenant », what the
// keeper shown is doing; its keepers (a line each, for a task steward: a click filters its queue and picks who is talked to); its queue (at work,
// to tell, handled with their outcome); its rule, folded. A switch turns the whole panel into the conversation with the keeper, and back: the
// message being typed stays. Its menu ⋯ has its place in the header (`menu` slot). A routine opens it with no entry: BoardRoutines reduced to it,
// with its actions, then the brief of its card. Presenter: the page reads and acts; the brick decides who is in charge, which card is next, when.
import type { BoardKeeper, BoardStewardState, BoardStewardsView } from "../../utils/boardStewards";
import type { BoardRoutine } from "../../utils/boards";

const props = defineProps<{
  board: { id: string; name: string }; entry: BoardStewardState | undefined; routine: BoardRoutine | undefined; stateLabel: string; states: { id: string; label: string }[];
  keeper: string; target: BoardKeeper | undefined; session: { id: string; name: string } | null; run: Schemas["Detail"] | null; chat: Chat | null; draft: boolean;
  now: number; busy: boolean; failure: string; saying: boolean; sayFailure: string;
}>();
const open = defineModel<boolean>("open", { required: true });
const view = defineModel<BoardStewardsView>("view", { required: true });
const message = defineModel<string>("message", { required: true });
defineEmits<{ choose: [name: string]; tell: []; ask: []; run: [id: string]; switch: [id: string, on: boolean] }>();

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
const label = (state: string) => props.states.find((s) => s.id === state)?.label ?? state;
const queue = computed(() => (m.value ? boardQueue(m.value, props.keeper, props.now, label) : { current: [], upcoming: [], handled: [] }));
const card = computed(() => (m.value && props.target ? boardQueue(m.value, props.target.name, props.now, label).current[0] : undefined));
const who = computed(() => {
  const e = m.value;
  if (!e) return { name: "", sub: "", initial: "" };
  const agents = [...new Set(e.post.agents.map((a) => a.agent))];
  if (e.kind === "task") return { name: e.keepers.length ? `${e.keepers.length} ${e.keepers.length > 1 ? "gardiens" : "gardien"} · ${agents.join(", ")}` : "Aucun gardien", sub: e.keepers.map((k) => k.name).join(" · ") || "aucun gardien encore", initial: String(e.keepers.length || "·") };
  return { name: agents[0] ?? "", sub: e.keepers[0]?.name ?? "à naître", initial: (agents[0] ?? "?").slice(0, 1).toUpperCase() };
});
const pick = (v: BoardStewardsView) => { view.value = v; };
const views = computed(() => [
  { id: "activity" as const, label: "Activité" },
  { id: "talk" as const, label: props.draft && view.value !== "talk" ? "Conversation · message en cours" : "Conversation", disabled: !props.session, hint: props.session ? undefined : "Personne à qui parler : il n'est pas encore né" },
]);
</script>

<template>
  <USlideover v-model:open="open" :title="title" :description="context" :ui="{ content: 'stewards-panel', body: view === 'talk' && m ? 'stewards-panel__body stewards-panel__body--talk' : 'stewards-panel__body' }">
    <template v-if="m" #actions><slot name="menu" /></template>
    <template v-if="m" #body>
      <header class="steward-head">
        <div class="steward-who">
          <span class="steward-avatar" :data-status="m.status" aria-hidden="true">{{ who.initial }}</span>
          <div class="steward-who__id"><b data-test="steward-who">{{ who.name }}</b><small>{{ who.sub }}</small></div>
          <div class="steward-who__cost" title="Coût cumulé du poste, relèves comprises"><b class="num" data-test="steward-cost">{{ usd(m.cost_usd) }}</b><small>{{ boardSessionsText(m) }}</small></div>
        </div>
        <p class="steward-state">
          <BasePill :data-status="m.status" data-test="stewards-status"><span class="steward-dot" :data-status="m.status" />{{ BOARD_STEWARD_STATUS[m.status] }}</BasePill>
          <span data-test="steward-since">{{ boardSinceText(m, now) }}</span>
        </p>
        <BaseSegmented :model-value="view" :options="views" label="Vue du panneau" data-test="steward-view" @update:model-value="pick" />
      </header>
      <BoardStewardTalk v-if="view === 'talk'" v-model:message="message" :entry="m" :target="target?.name ?? ''" :session="session" :chat="chat" :busy="saying" :failure="sayFailure" :now="now" @choose="$emit('choose', $event)" @tell="$emit('tell')" />
      <template v-else>
        <section class="steward-sec">
          <p class="steward-section"><span class="steward-label">Maintenant<template v-if="m.kind === 'task' && target"> · {{ target.name }}</template></span></p>
          <BoardStewardNow :entry="m" :keeper="target" :card="card" :run="boardRunOf(run, now)" :board="board.id" :now="now" />
        </section>
        <section v-if="m.kind === 'task' && m.keepers.length" class="steward-sec">
          <p class="steward-section"><span class="steward-label">Gardiens</span><small>un clic filtre la file et choisit à qui parler</small></p>
          <BoardStewardKeepers :entry="m" :chosen="keeper" :target="target?.name ?? ''" :now="now" @choose="$emit('choose', $event)" />
        </section>
        <BoardStewardLine :board="board.id" :queue="queue" :keeper="keeper" :held="m.status === 'off'" @unfilter="$emit('choose', keeper)" />
        <BoardStewardRule :entry="m" :state-label="stateLabel" :now="now" @ask="$emit('ask')" />
      </template>
    </template>
    <template v-else-if="routine" #body>
      <BoardRoutines :board="board.id" :routines="[routine]" :now="now" :busy="busy" :failure="failure" @run="$emit('run', $event)" @switch="(id, on) => $emit('switch', id, on)" />
      <h3 class="stewards-panel__label">Brief de sa carte</h3>
      <pre class="stewards-panel__pre" data-test="stewards-brief">{{ routine.routine.brief }}</pre>
    </template>
    <template v-if="m && view !== 'talk'" #footer>
      <div class="stewards-panel__foot">
        <UButton :label="m.status === 'off' ? 'Reprendre' : 'Suspendre'" :icon="m.status === 'off' ? 'i-lucide-play' : 'i-lucide-pause'" color="neutral" variant="outline" :loading="busy" data-test="board-stewards-switch" @click="$emit('switch', m.id, m.status === 'off')" />
        <BaseTalkButton v-if="session" :name="session.name" labelled @talk="pick('talk')" />
      </div>
      <p class="stewards-panel__note" data-test="board-stewards-switch-note">Suspendre vaut pour tout le poste (tous ses task stewards), sur cette machine ; le fichier du board ne change pas.</p>
      <p v-if="failure" class="stewards-panel__note" role="alert">{{ failure }}</p>
    </template>
  </USlideover>
</template>
