<script setup lang="ts">
// The panel of what watches a board, the same slide-over as its Steward's (480 px, full screen on a phone, closed by Escape). A task steward or a
// stage steward (the archivist's included), with no tab, read from top to bottom: who it is, its status, what it has cost; « Maintenant », what the
// keeper shown is doing; for a stage steward, « Relèves » (its sessions, the cards each had, BoardStewardReliefs); its keepers (a line each, for a task steward: a click filters its queue and picks who is talked to); its queue (at work,
// to tell, handled with their outcome); its rule, folded. A switch turns the whole panel into the conversation with the keeper, and back: the
// message being typed stays. Its menu ⋯ is in the header (relieve, suspend or resume, ask for a change of rule), each act confirmed over the panel. A routine opens it with no entry: BoardRoutines reduced to it,
// with its actions, then the brief of its card. Presenter: the page reads and acts; the brick decides who is in charge, which card is next, when.
import type { BoardKeeper, BoardRelief, BoardStewardState, BoardStewardsView } from "../../utils/boardStewards";
import type { BoardRoutine } from "../../utils/boardRoutines";

const props = defineProps<{
  board: { id: string; name: string }; entry: BoardStewardState | undefined; routine: BoardRoutine | undefined; stateLabel: string; states: { id: string; label: string }[];
  keeper: string; target: BoardKeeper | undefined; session: { id: string; name: string } | null; live: { session: string; signature: string } | null;
  now: number; busy: boolean; failure: string; asking: "" | "relieve" | "suspend" | "resume"; relief: BoardRelief | null;
}>();
const open = defineModel<boolean>("open", { required: true });
const view = defineModel<BoardStewardsView>("view", { required: true });
const reason = defineModel<string>("reason", { required: true });
const relievedKeeper = defineModel<string>("relievedKeeper", { required: true });
defineEmits<{ choose: [name: string]; ask: []; run: [id: string]; switch: [id: string, on: boolean]; confirming: [what: "relieve" | "suspend" | "resume"]; dismiss: []; relieve: [] }>();

const drafted = ref(false);   // a message is being written in the conversation, which stays mounted (hidden) behind the activity
const { t } = useI18n();
const tongue = useTongue();
const m = computed(() => props.entry);
const title = computed(() => {
  if (props.routine) return props.routine.routine.label;
  if (!m.value) return "";
  if (m.value.kind === "task") return t("board.stewards.task");
  return m.value.archiving ? t("board.panel.archivistTitle", { state: props.stateLabel }) : t("board.panel.stageTitle", { state: props.stateLabel });
});
const context = computed(() => {
  if (props.routine) return t("board.panel.routine", { board: props.board.name });
  if (!m.value) return "";
  return m.value.kind === "task" ? t("board.panel.taskContext", { board: props.board.name }) : t("board.panel.stageContext", { state: props.stateLabel });
});
const label = (state: string) => props.states.find((s) => s.id === state)?.label ?? state;
const queue = computed(() => (m.value ? boardQueue(m.value, props.keeper, props.now, label, tongue.value) : { current: [], upcoming: [], handled: [] }));
const card = computed(() => (m.value && props.target ? boardQueue(m.value, props.target.name, props.now, label, tongue.value).current[0] : undefined));
const who = computed(() => {
  const e = m.value;
  if (!e) return { name: "", sub: "", initial: "" };
  const agent = e.post.agent_name || e.post.agent;
  if (e.kind === "task") return { name: e.keepers.length ? t("board.panel.keepers", { n: e.keepers.length, agents: agent }) : t("board.panel.noKeeper"), sub: e.keepers.map((k) => k.name).join(" · ") || t("board.panel.noKeeperYet"), initial: String(e.keepers.length || "·") };
  return { name: agent, sub: e.keepers[0]?.name ?? t("board.panel.toBeBorn"), initial: (agent || "?").slice(0, 1).toUpperCase() };
});
const pick = (v: BoardStewardsView) => { view.value = v; };
const views = computed(() => [
  { id: "activity" as const, label: t("board.panel.activity") },
  { id: "talk" as const, label: drafted.value && view.value !== "talk" ? t("board.panel.talkDraft") : t("board.panel.talk"), disabled: !props.session, hint: props.session ? undefined : t("board.panel.nobody") },
]);
</script>

<template>
  <USlideover v-model:open="open" :title="title" :description="context" :ui="{ content: 'stewards-panel', body: view === 'talk' && m ? 'stewards-panel__body stewards-panel__body--talk' : 'stewards-panel__body' }">
    <template v-if="m" #actions>
      <BoardStewardMenu :entry="m" :keeper="target" :refusal="boardReliefRefusal(m, target, now, tongue)" @relieve="$emit('confirming', 'relieve')" @suspend="$emit('confirming', 'suspend')" @resume="$emit('confirming', 'resume')" @ask="$emit('ask')" />
    </template>
    <template v-if="m" #body>
      <header class="steward-head">
        <div class="steward-who">
          <span class="steward-avatar" :data-status="m.status" aria-hidden="true">{{ who.initial }}</span>
          <div class="steward-who__id"><b data-test="steward-who">{{ who.name }}</b><small>{{ who.sub }}</small></div>
          <div class="steward-who__cost" :title="t('board.panel.costTitle')"><b class="num" data-test="steward-cost">{{ usd(m.cost_usd) }}</b><small>{{ boardSessionsText(m, tongue) }}</small></div>
        </div>
        <p class="steward-state">
          <BasePill :data-status="m.status" data-test="stewards-status"><span class="steward-dot" :data-status="m.status" />{{ boardStewardStatus(m.status, tongue) }}</BasePill>
          <span data-test="steward-since">{{ boardSinceText(m, now, tongue) }}</span>
        </p>
        <BaseSegmented :model-value="view" :options="views" :label="t('board.panel.viewLabel')" data-test="steward-view" @update:model-value="pick" />
      </header>
      <!-- Kept mounted behind the activity (`v-show`): the draft mark on the switch is the region's, and a conversation read when the panel opens shows at once (pinned by StewardsPanel.test). -->
      <BoardStewardTalk v-show="view === 'talk'" :entry="m" :target="target?.name ?? ''" :session="session" @choose="$emit('choose', $event)" @draft="drafted = $event" />
      <template v-if="view !== 'talk'">
        <section class="steward-sec">
          <p class="steward-section"><span class="steward-label">{{ t('board.panel.now') }}<template v-if="m.kind === 'task' && target"> · {{ target.name }}</template></span></p>
          <SessionNowRegion v-slot="{ run }" :session="live?.session ?? ''" :signature="live?.signature ?? ''" :now="now">
            <BoardStewardNow :entry="m" :keeper="target" :card="card" :run="run" :board="board.id" :now="now" :relief="relief" @resume="$emit('confirming', 'resume')" @relieve="$emit('confirming', 'relieve')" />
          </SessionNowRegion>
        </section>
        <section v-if="m.kind === 'stage'" class="steward-sec" data-test="steward-reliefs">
          <p class="steward-section"><span class="steward-label">{{ t('board.reliefs.title') }}</span><small class="num">{{ m.reliefs.length }}</small></p>
          <BoardStewardReliefs :reliefs="m.reliefs" :reliefs-out="m.reliefs_out" :agents="m.agents" :states="states" :now="now" />
        </section>
        <section v-if="m.kind === 'task' && m.keepers.length" class="steward-sec">
          <p class="steward-section"><span class="steward-label">{{ t('board.panel.keepersLabel') }}</span><small>{{ t('board.panel.keepersHint') }}</small></p>
          <BoardStewardKeepers :entry="m" :chosen="keeper" :target="target?.name ?? ''" :now="now" @choose="$emit('choose', $event)" />
        </section>
        <BoardStewardLine :board="board.id" :queue="queue" :keeper="keeper" :held="m.status === 'off'" :kind="m.kind" @unfilter="$emit('choose', keeper)" />
        <BoardStewardRule :entry="m" :state-label="stateLabel" :now="now" @ask="$emit('ask')" />
      </template>
    </template>
    <template v-else-if="routine" #body>
      <BoardRoutines :board="board.id" :routines="[routine]" :now="now" :busy="busy" :failure="failure" @run="$emit('run', $event)" @switch="(id, on) => $emit('switch', id, on)" />
      <h3 class="stewards-panel__label">{{ t('board.panel.routineBrief') }}</h3>
      <pre class="stewards-panel__pre" data-test="stewards-brief">{{ routine.routine.brief }}</pre>
    </template>
    <template v-if="m && view !== 'talk'" #footer>
      <div class="stewards-panel__foot">
        <BaseTalkButton v-if="session" :name="session.name" labelled @talk="pick('talk')" />
      </div>
      <p v-if="failure && !asking" class="stewards-panel__note" role="alert">{{ failure }}</p>
    </template>
  </USlideover>
  <BoardStewardConfirm v-if="m" v-model:reason="reason" v-model:keeper="relievedKeeper" :kind="asking" :entry="m" :state-label="stateLabel" :now="now" :busy="busy" :failure="failure"
                       @close="$emit('dismiss')" @confirm="asking === 'relieve' ? $emit('relieve') : $emit('switch', m.id, asking === 'resume')" />
</template>
