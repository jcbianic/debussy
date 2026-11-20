<script setup lang="ts">
// Orchestrator: a board, its cards; the page its entry in the sidebar opens. Two views, chosen in its header and kept in the URL: its
// cards in columns that share the whole width, a search among them (title, brief, number, kept in the URL) and a filter to the cards of one agent (the number of a recruit in the rail, `?agent=`, a chip in the tools), a way to put one on it, in the column of the state a card is born in (a card is
// created and seen in its board), to arm one from an issue of its groups when it declares some, its capacity (the places of the cards
// at work, a minus and a plus that set it; the cards that wait their turn in the rail), to move them, to relaunch one and to fold them
// to a line; or the board's own journal, what happened to it and what its master notes in it. Its master (a post's board has none) has its
// pill in the header, whose click opens a panel with the conversation. In the rail, which folds to give its width back to the columns,
// its master first (its conversations, which open its panel), its recruits (the agents that hold its posts, the head crowned: a panel of conversation each, or the agent's page), its routines (the cards it opens by itself: when, what holds them), where its
// definition is and who holds a post of it, its cards' journal (their lines, all of them or those written at one of its states). « Supprimer » (a board of its own, never a post's), in its
// actions beside « Configurer » and as a command of the palette, asks for the board's name before it deletes it with its cards. A board whose definition no longer reads is still opened: why, in place of its cards,
// which wait for it to be repaired, and its master to help. Its configuration is a page of the instance. It alone reads and acts; the
// components present.
import { BOARD_COMMANDS, type BoardTab } from "../../utils/boards";

definePageMeta({ crumbs: [{ param: "id" }], commands: BOARD_COMMANDS });
const route = useRoute();
const router = useRouter();
const id = computed(() => String(route.params.id));
const tab = computed(() => boardTab(route.query));
// What is searched among its cards lives in the URL (`?q=`), like the view.
const search = ref(boardSearch(route.query));
// The agent whose cards are shown lives there too (`?agent=`), beside the search and kept when the view changes.
const agent = ref(boardAgent(route.query));
const showTab = (t: BoardTab) => router.replace({ query: { ...boardTabQuery(t), ...boardSearchQuery(search.value), ...boardAgentQuery(agent.value) } });
watch(search, (text) => router.replace({ query: { ...route.query, q: undefined, ...boardSearchQuery(text) } }));
watch(agent, (who) => router.replace({ query: { ...route.query, agent: undefined, ...boardAgentQuery(who) } }));
const b = useBoard(id, search, agent);
const { data, error, routines, routining, runRoutine, switchRoutine, columns, strays, count, openCards, looking, look, describing, editLook, turns, awaiting, stats, waiting, capacitating, setCapacity, applyPreset, setBoardPause, stateLines, setStateCapacity, setStatePause, relaunching, newCard, open, adding, arming, armOpen, armable, reading, armed, message, files, telling, newType, typing, asking } = b;
const removal = useBoardRemoval(id);   // « Supprimer »: a confirmation that asks for the board's name
const { ready: limitsReady, limits } = useLimits();
await limitsReady;
const { dense, folded, fold, foldAll } = useBoardFolds();
// Its journal: the lines of its cards, all of them or those written while a card was at one of its states.
const at = ref("");
const journal = useCardJournal(() => ({ board: id.value, state: at.value }), { poll: true });
const { who, lines, more, older } = journal;
const now = useNow();
// The columns draw the cards; the routes are named here: a card's page on its board, a session's by its id.
const cardTo = (card: { board: string; id: number }) => boardCardPath(card.board, card.id);
const sessionTo = (key: string) => sessionPath({ id: key });
// Its master's conversation, read while the panel is open; what is told is read again once told.
const talk = useBoardMaster(data, b.refresh);
const tell = async () => { if (await b.tell(talk.target.value)) await talk.told(); };
// From the rail: a conversation shown, or begun, in the panel.
const showTalk = (name: string) => { talk.pick(name); talk.open.value = true; };
const beginTalk = () => { talk.begin(); talk.open.value = true; };
// Its recruits (the agents that hold its posts): the pills that follow its master in the header, all of them in the rail; each one whose
// file lets the Director converse with it opens the same panel, SessionTalk, the agent's page draws too. The master's own panel is above.
const recruited = useBoardRecruits(id, () => data.value?.board.updated_at ?? "", () => data.value?.board.bounded ?? true, () => data.value?.board.name ?? "");
const head = computed(() => (data.value ? boardHeadOf(data.value.board) : undefined));
const pills = computed(() => boardRecruitPills(recruited.recruits.value, head.value));
// The number of a recruit filters the cards to its own (a second click, the chip's cross or another number take it off or replace it); from the journal it goes to the cards.
const filterTo = (who: string) => { agent.value = boardAgentFilter(agent.value, who); if (agent.value && tab.value !== "cards") showTab("cards"); };
const filtered = computed(() => recruited.recruits.value.find((r) => r.agent === agent.value) ?? (agent.value ? { agent: agent.value, agent_name: agent.value, has_face: false, missions: count.value } : undefined));
const noFilter = () => { agent.value = ""; };
const talkTo = (agent: string) => { if (agent === head.value) talk.open.value = true; else recruited.show(agent); };
// Its commands' acts (ADR 0031; its meta declares them): the previous and the next conversation, while the panel is open with two or more.
useCommands(() => boardActs(talk.open.value && talk.walkable.value.length > 1 ? talk.step : undefined, data.value && !boardIsPost(data.value.board) ? () => { removal.open.value = true; } : undefined));
await Promise.all([b.ready, journal.ready, recruited.ready]);
useHead({ title: computed(() => `${data.value?.board.name ?? id.value}`) });
</script>

<template>
  <AppPage v-if="data" rail-label="Board">
    <template #title><BaseMark :icon="boardIcon(data.board)" :tint="data.board.color" size="l" data-test="board-mark" />{{ data.board.name }}<BasePill v-if="openCards" class="board-open num" data-test="board-open-count" :title="`${openCards} carte(s) ouverte(s)`">{{ openCards }}</BasePill></template>
    <template #meta>
      <BaseMeta v-if="data.board.problem" data-test="board-meta"><span>définition illisible</span></BaseMeta>
    </template>
    <template #description><BoardDescription :text="data.board.description" line /></template>
    <template #actions>
      <BoardMasterPill v-if="data.board.master" :board="data.board" :master="data.master ?? null" :persona="talk.masterPersona.value" :waiting="talk.waiting.value" @open="talk.open.value = true" />
      <BoardRecruitPills :shown="pills.shown" :more="pills.more" @open="recruited.show" />
      <UButton v-if="!data.board.problem && tab === 'cards'" class="page-head__compact" icon="i-lucide-search" color="neutral" variant="outline" aria-label="Chercher une carte du board" title="Chercher une carte" data-test="board-search-jump" @click="focusSearch" />
      <BaseSegmented class="page-head__compact" :model-value="tab" :options="BOARD_TABS" label="Vue du board" data-test="board-tab-compact" @update:model-value="showTab" />
      <BoardMore :configurable="!boardIsPost(data.board)" :removable="!boardIsPost(data.board)" :to="boardConfigPath(data.board.id)" @edit="editLook" @remove="removal.open.value = true" />
    </template>
    <template #tools>
      <BoardTools v-model:search="search" :agent="filtered" :turns="turns" :awaiting="awaiting" :presets="data.board.presets" :preset="data.board.preset" :modified="data.board.modified" :busy="capacitating.busy.value"
                  :tab="tab" :dense="dense" :problem="!!data.board.problem" @set="setCapacity" @pause="setBoardPause" @apply="applyPreset" @tab="showTab" @fold="foldAll" @clear="noFilter" />
    </template>
    <BoardRemove v-if="!boardIsPost(data.board)" v-model:open="removal.open.value" v-model:typed="removal.typed.value" :board="data.board" :removal="removal.removal.value" :busy="removal.removing.busy.value" :error="removal.removing.failure.value || removal.reading.failure.value" @confirm="removal.remove" />
    <BoardEditLook v-model:open="looking" v-model:form="look" :icons="limits?.board.icons ?? []" :colors="limits?.board.colors ?? []" :busy="describing.busy.value" :error="describing.failure.value" @submit="b.describe" />
    <BoardJournal v-if="tab === 'journal'" :journal="data.journal" />
    <BaseNotice v-else-if="data.board.problem" tone="bad" icon="i-lucide-file-warning" data-test="board-unreadable">{{ boardUnreadableText(data.board) }}</BaseNotice>
    <template v-else>
      <BaseNotice v-if="filtered && !count" tone="info" icon="i-lucide-users" data-test="board-no-agent-card">
        {{ search.trim() ? `Aucune carte de ${filtered.agent_name} ne correspond à « ${search.trim()} ».` : `${filtered.agent_name} n'a aucune carte en cours sur ce board.` }}
        <button type="button" class="board-recruits__link" data-test="board-no-agent-all" @click="noFilter">Voir toutes les cartes</button>
      </BaseNotice>
      <BaseNotice v-else-if="search.trim() && !count" tone="info" icon="i-lucide-search-x" data-test="board-no-match">Aucune carte ne correspond à « {{ search.trim() }} ».</BaseNotice>
      <BaseNotice v-if="!data.board.types.length" tone="info" icon="i-lucide-shapes" data-test="board-no-type">Ce board n'a pas encore de type de carte : aucune carte ne s'y pose avant. Demandez-en un à son master.</BaseNotice>
      <BaseNotice v-if="capacitating.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="board-capacity-error">{{ capacitating.failure.value }}</BaseNotice>
      <BaseNotice v-if="relaunching.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="board-relaunch-error">{{ relaunching.failure.value }}</BaseNotice>
      <BaseColumns :columns="columns" :strays="strays" :busy="relaunching.busy.value" :now="now" :dense="dense" :folded="folded"
                   :card-to="cardTo" :session-to="sessionTo" @relaunch="b.relaunch" @fold="fold">
        <template #limit="{ state }">
          <BoardColumnLimit v-if="boardLimitedState(data.board.states, state)" :state="boardLimitedState(data.board.states, state)!" :line="stateLines[state]" :busy="capacitating.busy.value" @capacity="setStateCapacity" @pause="setStatePause" />
        </template>
        <template #start>
          <BoardNewType v-if="!data.board.types.length" v-model:open="typing" v-model:form="newType" :busy="asking.busy.value" :error="asking.failure.value" @submit="b.askType" />
          <BoardNewCard v-else v-model:open="open" v-model:form="newCard" :types="data.board.types" :states="data.board.states" :born="data.board.states.find((s) => s.start)?.label" :trigger="boardCardWord(data.board).new" :title="boardCardWord(data.board).new" :busy="adding.busy.value" :error="adding.failure.value" @submit="b.addCard" />
          <BoardArm
            v-if="boardArmOffered(data.board)" v-model:open="armOpen" v-model:form="arming" :board="data.board.id" :groups="data.board.issues"
            :armable="armable" :reading="reading.busy.value" :read-failure="reading.failure.value" :busy="armed.busy.value" :error="armed.failure.value" @read="b.readIssues" @submit="b.arm"
          />
        </template>
      </BaseColumns>
    </template>
    <template #rail>
      <BoardMasterRail :detail="data" :now="now" :persona="talk.masterPersona.value" @pick="showTalk" @begin="beginTalk" />
      <BoardRecruits :recruits="recruited.recruits.value" :head="head" :agent="agent" :adding="recruited.adding.value" :options="recruited.options.value" :added="recruited.added.value"
                     :written="recruited.written.value" :warned="recruited.warned.value" :busy="recruited.recruiting.busy.value" :failure="recruited.recruiting.failure.value"
                     @open="talkTo" @filter="filterTo" @toggle="recruited.toggle" @recruit="recruited.recruit" @dismiss="recruited.dismiss" />
      <BaseFold v-if="!data.board.problem" title="En attente" icon="i-lucide-clock" :count="waiting.length">
        <BoardLine :board="data.board.id" :cards="waiting" />
      </BaseFold>
      <BaseFold v-if="!data.board.problem" title="Stats" icon="i-lucide-chart-column">
        <BoardStatsFacts :stats="stats" />
      </BaseFold>
      <BaseFold v-if="!data.board.problem && routines.length" title="Routines" icon="i-lucide-repeat" :count="routines.length">
        <BoardRoutines :board="data.board.id" :routines="routines" :now="now" :busy="routining.busy.value" :failure="routining.failure.value" @run="runRoutine" @switch="switchRoutine" />
      </BaseFold>
      <BoardRail :detail="data" />
      <BaseFold title="Journal des cartes" icon="i-lucide-scroll-text">
        <BoardJournalState v-model="at" :states="data.board.states" />
        <CardJournal v-model:who="who" :lines="lines" :more="more" :busy="journal.busy.value" :failure="journal.failure.value" :now="now" wide
                     empty="Rien n'est écrit sur ses cartes." @older="older" />
      </BaseFold>
    </template>
    <BoardMaster v-if="data.board.master" v-model:open="talk.open.value" v-model:message="message" v-model:files="files" v-model:archived="talk.archived.value" :board="data.board" :master="talk.session.value" :conversations="talk.conversations.value" :selected="talk.selected.value"
                 :fresh="talk.fresh.value" :chat="talk.chat.value" :now="now" :busy="telling.busy.value || talk.archiving.busy.value" :failure="telling.failure.value || talk.archiving.failure.value"
                 @tell="tell" @pick="talk.pick" @begin="talk.begin" @archive="talk.archive" />
    <SessionTalk v-model:open="recruited.open.value" v-model:message="recruited.message.value" :title="recruited.title.value" :context="recruited.context.value" :conversations="recruited.conversations.value" :session="recruited.session.value"
                 :selected="recruited.selected.value" :fresh="recruited.fresh.value" :chat="recruited.chat.value" :now="now" :busy="recruited.telling.busy.value" :failure="recruited.telling.failure.value"
                 speech="Dire à l'agent, à propos du board" start="Pas encore de conversation sur ce board : le premier message la fait naître. L'agent lit le board et son dépôt ; on lui demande de n'y rien écrire."
                 @tell="recruited.tell" @pick="recruited.pick" @begin="recruited.begin" />
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Board introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
