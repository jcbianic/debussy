<script setup lang="ts">
// Orchestrator: a board, its cards; the page its entry in the sidebar opens. Four views (the fourth, `?view=clone`, its clone's branches, only for a board that has a repository: CardCloneRegion, card 476), chosen in its header and kept in the URL: its
// cards in columns that share the whole width, a search among them (title, brief, number, kept in the URL) and a filter to the cards of one agent (the number of a recruit in the rail, `?agent=`, a chip in the tools), a way to put one on it, in the column of the state a card is born in (a card is
// created and seen in its board), to arm one from an issue of its groups when it declares some, its capacity (the places of the cards
// at work, a minus and a plus that set it; the cards that wait their turn in the rail), to move them, to relaunch one and to fold them
// to a line; or what it delivered (`?view=delivered`, ADR 0111), a tile per theme, read only while that tab is shown; or its journal, the frieze of what happened to it and to its cards, in the whole width. In its header, which stays at the top, its team: its
// Steward first (its crowned face, name and state, a post's board having none; `s`), then five faces with their state and « +N » that opens the whole team
// (`e`), where an agent is recruited; every click on an agent (the faces of a tile too) goes through `openAgent`, every click on a post through `openPost`; a tile's pills lead where `cardTabPath` says. In the head of a column that asks for it (`drain = true`), the time it would take to empty (`useBoardDrains`, read once). In the head of each watched state of the columns its watch mark
// (its stage steward's face and state; a state with no stage steward shows none); a click on a steward, a mark, a row of the Veille or a stalled card's keeper opens its panel (BoardStewardsPanel), where one
// converses with its session. What waits for a verdict is taken on the card's page: a tile's « Trancher » and the header's pill lead there. In the rail, which folds to give its width back to the columns,
// its Routines, after « En attente » (the cards it opens by itself: when, what holds them; a click opens the routine's own panel, BoardRoutinePanel), its Veille (the guard, the states watched), where its
// definition is and who holds a post of it, its cards' journal (their lines, all of them or those written at one of its states), folded: read and drawn once opened, or in its tab. « Supprimer » (a board of its own, never a post's), in its
// actions beside « Configurer » and as a command of the palette, asks for the board's name before it deletes it with its cards. A board whose definition no longer reads is still opened: why, in place of its cards,
// which wait for it to be repaired, and its steward to help. Its configuration is a page of the instance. It alone reads and acts; the
// components present. It is drawn whole, the browser's draw too: the page waits for the reads that make its geometry (the board, its team, its columns' marks), the server for the journal and the delivered ones as well (card 532).
import { BOARD_COMMANDS } from "../../../utils/boards";
import { boardGates, boardGateCards } from "../../../utils/boardGates";
import type { BoardTab } from "../../../utils/boardAddress";
import type { JournalAttachment, JournalLine } from "~/utils/journal";

definePageMeta({ crumbs: [{ param: "id" }], commands: { page: BOARD_COMMANDS.page, list: [...BOARD_COMMANDS.list, ...CLONE_COMMANDS.list] } });   // the clone's commands are given by its region, only while its tab is open
const route = useRoute();
const router = useRouter();
const tongue = useTongue();
const id = computed(() => String(route.params.id));
const copy = useCopyId();
// What is searched among its cards lives in the URL (`?q=`), like the view.
const search = ref(boardSearch(route.query));
// The agent whose cards are shown lives there too (`?agent=`), beside the search and kept when the view changes.
const agent = ref(boardAgent(route.query));
const showTab = (t: BoardTab) => router.replace({ query: { ...boardTabQuery(t), ...boardSearchQuery(search.value), ...boardAgentQuery(agent.value), ...boardLotQuery(lot.value) } });
watch(search, (text) => router.replace({ query: { ...route.query, q: undefined, ...boardSearchQuery(text) } }));
watch(agent, (who) => router.replace({ query: { ...route.query, agent: undefined, ...boardAgentQuery(who) } }));
// The lot whose cards are shown lives there too (`?lot=`), on the same pattern (card 584): a click on a chip of the strip or on a tile's pip sets it, a second one lifts it.
const lot = ref(boardLot(route.query));
watch(lot, (name) => router.replace({ query: { ...route.query, lot: undefined, ...boardLotQuery(name) } }));
const filterLot = (name: string) => { lot.value = lot.value === name ? "" : name; };
provide(TILE_STEADY, ref(true));   // its tiles gain no block and change no message kind while the page is open: the pills announce, the next arrival draws (card 532)
const b = useBoard(id, search, agent, lot);
const lotting = b.lotting;   // a card put in a lot from its tile: its refusal (LANDED, LOT) shows above the columns
const { data, error, routines, routining, runRoutine, switchRoutine, columns, strays, splits, count, openCards, looking, look, describing, editLook, turns, awaiting, pinned, toDecide, longest, stats, waiting, capacitating, setCapacity, applyPreset, setBoardPause, stateLines, setStateCapacity, setStatePause, relaunching, newCard, open, adding, arming, armOpen, armable, reading, armed, newType, typing, asking } = b;
const cloned = computed(() => !!data.value?.clones.length);   // a board with no repository has no clone tab
const tab = computed(() => boardTab(route.query, cloned.value));
const cloneAlert = useCardCloneAlert(id, cloned);   // read at each mount in the browser (the dot of the Clone tab), even when the clone is not shown
const tabs = computed(() => boardTabs(tongue.value, cloned.value && { alert: cloneAlert.value }));
// What it delivered, in clusters by theme (ADR 0111): read only while its tab is shown.
// The release lens (T4) reads GitHub and the clone, outside the ledger: only once it is wanted (its filter opened, the axis on, or a `release=` in the address).
const lensOpened = ref(false);
const axis = computed(() => deliveredAxis(route.query));
const lensWanted = computed(() => tab.value === "delivered" && !data.value?.board.problem && (lensOpened.value || axis.value || deliveredFilter(route.query).releases.length > 0));
const releases = useBoardReleases(id, () => lensWanted.value);
const lens = computed(() => deliveredLens({ wanted: lensWanted.value, reading: releases.reading.value, failure: releases.failure.value, read: releases.releases.value }));
const delivered = useBoardDelivered(id, search, () => tab.value === "delivered" && !data.value?.board.problem, () => releases.releases.value);
// The shape of the delivered (`?shape=`): the network, or the islands on a phone screen unless the URL says otherwise.
const phone = ref(false);
onMounted(() => { phone.value = window.matchMedia(`(max-width: ${DELIVERED_NARROW - 1}px)`).matches; });
const shape = computed(() => deliveredShape(route.query, phone.value));
const chooseAxis = (on: boolean) => router.replace({ query: { ...route.query, axis: undefined, ...deliveredAxisQuery(on) } });
const chooseShape = (s: DeliveredShape) => router.replace({ query: { ...route.query, shape: undefined, ...deliveredShapeQuery(s, phone.value) } });
// What watches it (the Veille): its stewards, read again and again; the panel of one, and the conversation with its session.
const veille = useBoardStewards(id, () => !!data.value?.board.problem);
// A link to its Routines (a card's mark, its page: `?rail=routines&routine=`) is read in the browser only, once the board is read and its fold drawn: the address is cleared, the section shown
// (the rail says how: open, a popover, the drawer) and the routine ringed. On the server, `asideShow` would write its request into the payload.
const aside = useAside();
const routineChosen = ref("");
const routinesWanted = ref(false);
const browser = ref(false);
onMounted(() => { browser.value = true; });
watch([() => boardRoutineAsked(route.query), browser], async ([asked]) => {
  if (asked === null || !browser.value) return;
  routineChosen.value = asked;
  await router.replace({ query: { ...route.query, rail: undefined, routine: undefined } });   // the address first: a navigation closes the rail's popover, which the section must not meet
  routinesWanted.value = true;
}, { immediate: true });
watch([routinesWanted, () => !!data.value, () => !!data.value?.board.routines.length], async ([wanted, read, drawn]) => {
  if (!wanted || !read) return;
  routinesWanted.value = false;   // asked once: a board without routines answers nothing, and shows nothing later
  if (!drawn) return;
  await nextTick();
  asideShow(aside, "board-page-routines");
}, { immediate: true });
const routineShown = ref("");   // the routine whose panel is open; "": closed
const routineOne = computed(() => routines.value.find((r) => r.routine.id === routineShown.value));
const routineOpen = computed({ get: () => !!routineOne.value, set: (v: boolean) => { if (!v) routineShown.value = ""; } });
const listed = useBoardList();   // the sidebar's read (the same key): its name and mark while the board is read
const shown = computed(() => data.value?.board ?? listed.boards.value.find((x) => x.id === id.value));
useCrumbName(id, () => shown.value?.name);   // the crumb says the board's name, never its id
const removal = useBoardRemoval(id);   // « Supprimer »: a confirmation that asks for the board's name
const { ready: limitsReady, limits } = useLimits();
if (import.meta.server) await limitsReady;   // in the browser, nothing is waited for: the page is drawn at once
const narrowed = () => !!search.value || !!agent.value || !!lot.value;
const { dense, folds, fold, foldSplit, foldAll } = useBoardFolds(id.value, () => splits.value, narrowed);
// The cards cut into lanes, one a lot (card 597): not offered on a post's board, which has no lots.
const { byLot, toggle: toggleByLot, lanes, foldLane } = useBoardLanes(id.value, () => ({ columns: columns.value, splits: splits.value }), () => (data.value && !boardIsPost(data.value.board) ? data.value.board.lots : undefined), () => pinned.value, narrowed);
// Its journal: the lines of its cards, all of them or those written while a card was at one of its states.
const at = ref("");
const kinds = ref<readonly string[]>([]);   // the kinds kept (« Incidents »): beside the state, in the journal's tab and in the rail's
const journalOpen = ref(false);   // the rail's journal, folded: up to 500 lines a day are read and drawn only once it opens (or in its tab)
const journal = useJournal(() => `board:${id.value}`, { state: () => at.value, kinds: () => kinds.value, poll: true, shown: () => tab.value === "journal" || journalOpen.value });
const { who, lines, more, older, digest, goTo, rhythmOpen } = journal;
const now = useNow();
const clock = () => now.value;   // the page's clock for what it draws, a getter that does not change: each presenter draws again only when a time it says does
const today = computed(() => journalUtcDay(now.value));   // the day the glance says, which moves once a day
// The drain of the columns that ask for it, read once when the board opens (the stays replay every journal): none when no column asks.
/** The Gates of its cards (544): which are receivable, which are held and by what; the core judged, the rail counts cards. */
const gates = computed(() => boardGates(boardGateCards(columns.value, strays.value)));
const drained = useBoardDrains(id, () => columns.value.some((c) => c.drain));
// Where a line leads: a card's line to its page on this board, a deposit to its file; one read serves the tab and the fold.
const lineTo = (l: JournalLine) => (journalOwner(l).kind === "card" ? cardPath({ id: Number(journalOwner(l).ref) }) : "");
/** Where a number of the glance leads: a card to its page on this board; a board, the page itself. */
const ownerTo = (owner: string) => (owner.startsWith("card:") ? cardPath({ id: Number(owner.slice(5)) }) : "");
const fileTo = (l: JournalLine) => cardArtifactUrl(Number(journalOwner(l).ref), l.id);
const attachmentTo = (l: JournalLine, f: JournalAttachment) => cardFileUrl(Number(journalOwner(l).ref), f.name);
// The columns draw the cards; the routes are named here: a card's page on its board, a session's by its id.
const cardTo = (card: { id: number }) => cardPath(card);
const stateTo = (state: string, inLot?: string) => (inLot === '' ? '' : boardStatePath(id.value, state, search.value, agent.value, inLot ?? lot.value));   // a function of the page, not an arrow of its template, which would be a new prop at each of its renders, and BaseColumns would draw every tile again
const sessionTo = (key: string) => sessionPath({ id: key });
// A verdict is taken on the card's page: « Trancher » and the header's pill lead there.
const decide = (card: number) => navigateTo(cardPath({ id: card }));
const answering = useBoardAnswer(() => b.refresh());
// Its steward's conversation, read while the panel is open; what is told is read again once told.
const talk = useBoardSteward(data, b.refresh);
const narrow = useAside().narrow;
const evolving = talk.evolution;
const { boards: instanceBoards } = useBoardList();   // the instance's own board is named in the request's composer (the sidebar reads the same list)
// What is said in the panel goes to the handler of the request shown, or to the steward's conversation chosen; the conversation's region reads again. The request being written is the panel's field: its draft is here.
const send = async (text: string, attached: File[]) => {
  if (evolving.mode.value === "card") return evolving.say(text, attached);
  await b.tell(text, attached, talk.target.value);
  await Promise.all([talk.told(), veille.refresh()]);   // the watch is read on a slow tick: a gesture that puts an agent to work reads it at once
};
// The same for a word to a recruit and a card relaunched: the agent they wake shows at work now, not at the next tick.
const tellRecruit = async (text: string) => { await recruited.tell(text); await veille.refresh(); };
const relaunch = async (card: number) => { await b.relaunch(card); await veille.refresh(); };
const reply = async (...a: Parameters<typeof answering.answer>) => { await answering.answer(...a); await veille.refresh(); };
const retell = async (...a: Parameters<typeof answering.retell>) => { await answering.retell(...a); await veille.refresh(); };
const run = async (...a: Parameters<typeof runRoutine>) => { await runRoutine(...a); await veille.refresh(); };
const message = ref("");
const files = ref<File[]>([]);
// A request written in the panel: it opens a card of the instance's own board, and its handler's conversation is shown.
const ask = async () => { if (await evolving.ask(message.value, files.value)) { message.value = ""; files.value = []; } };
const evolution = computed(() => ({
  available: evolving.available.value, mode: evolving.mode.value, requests: evolving.requests.value, activity: evolving.activity.value, shown: evolving.shown.value, waiting: evolving.waiting.value,
  target: instanceBoards.value.find((x) => x.is_self)?.name ?? "",
}));
// Its team (the agents that hold its posts): its steward's pill and the faces that follow it in the header, all of them in the team behind « +N »; each one whose
// file lets the Director converse with it opens its panel, BoardAgentPanel: what it does, and the conversation the agent's page draws too (SessionTalkPane). The steward's own panel is above.
const recruited = useBoardRecruits(id, () => data.value?.board.updated_at ?? "", () => data.value?.board.bounded ?? true, () => data.value?.board.name ?? "");
const head = computed(() => (data.value ? boardHeadOf(data.value.board) : undefined));
const recruitedFace = computed(() => boardFaceOf(recruited.recruits.value, recruited.agent.value) ?? null);   // who the recruit's panel speaks to
const stewardFace = computed(() => (head.value ? boardFaceOf(recruited.recruits.value, head.value) : undefined));   // the same persona as the team's popover
const peek = ref("");   // the recruit whose peek is open (hover or focus on its face); "": none, and nothing is read
const peeked = useBoardAgentWork(id, peek);
const recruitedOne = computed(() => recruited.recruits.value.find((r) => r.agent === recruited.agent.value));
const agentWork = useBoardAgentWork(id, () => recruited.agent.value);   // the panel's work: the key of the peek's, so a hover then a click read once
const pills = computed(() => boardRecruitPills(recruited.recruits.value, head.value));
const moreAwait = computed(() => pills.value.more.some((r) => r.awaits));   // a conversation waits for the Director behind « +N »
const teamOpen = ref(false);   // the team behind « +N », which `e` also opens
const atWork = veille.atWork;   // who has a session at work (none while the board is unreadable: no state is said)
const working = computed(() => (atWork.value ? recruited.recruits.value.filter((r) => atWork.value!.includes(r.agent)).length : null));   // how many of the team are at work
// The agent that plays each card's handler, as the tiles draw it: its face and name from the recruits, its state from who is at work.
const handlers = computed(() => Object.fromEntries(recruited.recruits.value.map((r) => {
  const presence = boardPresence(atWork.value, r.agent);
  return [r.agent, { id: r.agent, name: r.agent_name, has_face: r.has_face, state: boardPresenceText(presence, tongue.value), presence }];
})));
const tilePresence = computed(() => ({ working: boardPresenceText("working", tongue.value), quiet: boardPresenceText("quiet", tongue.value) }));
const stewardPresence = computed(() => (head.value ? boardPresence(atWork.value, head.value) : undefined));
// The number of a recruit filters the cards to its own (a second click, the chip's cross or another number take it off or replace it); from the journal it goes to the cards.
const filterTo = (who: string) => { teamOpen.value = false; agent.value = boardAgentFilter(agent.value, who); if (agent.value && tab.value !== "cards") showTab("cards"); };
const filtered = computed(() => recruited.recruits.value.find((r) => r.agent === agent.value) ?? (agent.value ? { agent: agent.value, agent_name: agent.value, has_face: false, cards: count.value } : undefined));
const noFilter = () => { agent.value = ""; };
// From the Veille: the steward's panel, or the steward asked for a guard (the message written for it), or a change to a brief.
const { t } = useI18n();
const askGuard = () => talk.start(t("board.page.askGuard"));
const askChange = () => { veille.open.value = false; talk.open.value = true; };
// The two acts every click on an agent or a post goes through (the panels they open are today's; one panel will replace them): an agent's conversation (the steward's
// own panel for the head), and a post's panel (on the keeper named, if any).
const cardType = computed(() => (data.value?.board.types ?? []).find((ty) => ty.id === newCard.value.type) ?? data.value?.board.types[0]);   // the type of the card being put: the first by default; its tuning is offered when it declares it
const openAgent = (agent: string) => { teamOpen.value = false; if (!agent || agent === head.value) talk.open.value = true; else recruited.show(agent); };
// A state's mark shows the face and the state of the agent that watches it, read from the recruits and from who is at work.
const markAgent = (state: string) => { const m = boardStewardFor(veille.stewards.value, state); return m ? boardStewardAgent(m) : ""; };
const markFace = (state: string) => boardFaceOf(recruited.recruits.value, markAgent(state));
const markPresence = (state: string) => boardPresence(atWork.value, markAgent(state));
const openPost = (key: string, by = "") => veille.show(key, by);
// Its commands' acts (ADR 0031; its meta declares them): the steward's panel (`s`, shown or hidden) and the team (`e`), the previous and the next conversation, while the panel is open with two or more.
useCommands(() => boardActs({
  steward: data.value?.board.steward ? () => { talk.open.value = !talk.open.value; } : undefined,
  team: recruited.recruits.value.length ? () => { teamOpen.value = !teamOpen.value; } : undefined,
  step: talk.open.value && talk.walkable.value.length > 1 ? talk.step : undefined,
  axis: tab.value === "delivered" && shape.value === "network" ? () => chooseAxis(!axis.value) : undefined,
  remove: data.value && !boardIsPost(data.value.board) ? () => { removal.open.value = true; } : undefined,
}));
// What draws the page's geometry (the board, its team's faces, the columns' marks) is awaited before the first draw, the browser's too: a navigation keeps the page it leaves, under Suspense, until this one is whole, so nothing arrives after the rail (card 532). The journal and what is delivered sit behind a tab or a fold: the server alone waits for them.
await Promise.all([b.ready, recruited.ready, veille.ready]);
if (import.meta.server) await Promise.all([journal.ready, delivered.settled]);
useHead({ title: computed(() => `${shown.value?.name ?? id.value}`) });
useCrumbName(id, () => shown.value?.name);   // reached by its emitted id, its crumb says its name
</script>

<template>
  <AppPage v-if="data" :rail-label="$t('board.one')" :needs="columnsNeed(columns.length)">
    <template #title><BaseMark :icon="boardIcon(data.board)" :tint="data.board.color" size="l" data-test="board-mark" />{{ data.board.name }}<BoardAbout :text="data.board.description" /><BasePill v-if="openCards" class="board-open num" data-test="board-open-count" :title="$t('board.page.openCards', { n: openCards })">{{ openCards }}</BasePill></template>
    <template #meta>
      <BaseMeta v-if="data.board.problem" data-test="board-meta"><span>{{ $t('board.unreadableShort') }}</span></BaseMeta>
    </template>
    <template #actions>
      <UButton v-if="!boardIsPost(data.board)" size="sm" color="neutral" variant="outline" icon="i-lucide-list-checks" :to="planBoardPath(data.board.id)" :label="$t('board.page.plan')" data-test="board-plan-link" />
      <BoardToDecide v-if="!data.board.problem" :tally="toDecide" :first="longest" @open="decide" />
      <BoardStewardPill v-if="data.board.steward" :board="data.board" :steward="data.steward ?? null" :persona="stewardFace ?? talk.stewardPersona.value" :tally="talk.tally.value" :presence="stewardPresence" @open="openAgent(head ?? '')" />
      <BoardRecruitPills v-model:open="teamOpen" :shown="pills.shown" :more="pills.more.length" :all="recruited.recruits.value.length" :working="working" :at-work="atWork" :awaiting="moreAwait" :work="peeked.work.value" :held="recruited.open.value || talk.open.value" @open="openAgent" @peek="peek = $event" @talk="recruited.talk">
        <template #team>
          <BoardTeam :recruits="recruited.recruits.value" :head="head" :at-work="atWork" :agent="agent" :adding="recruited.adding.value" :options="recruited.options.value" :added="recruited.added.value"
                     :written="recruited.written.value" :warned="recruited.warned.value" :busy="recruited.recruiting.busy.value" :failure="recruited.recruiting.failure.value"
                     @open="openAgent" @filter="filterTo" @toggle="recruited.toggle" @recruit="recruited.recruit" @dismiss="recruited.dismiss" @copy="copy" />
        </template>
      </BoardRecruitPills>
      <UButton v-if="!data.board.problem && (tab === 'cards' || tab === 'clone')" class="page-head__compact" icon="i-lucide-search" color="neutral" variant="outline" :aria-label="$t('board.tools.search')" :title="$t('board.page.searchTitle')" data-test="board-search-jump" @click="focusSearch" />
      <BaseSegmented class="page-head__compact" :model-value="tab" :options="tabs" :label="$t('board.tools.tab')" data-test="board-tab-compact" @update:model-value="showTab" />
      <BoardMore :configurable="!boardIsPost(data.board)" :removable="!boardIsPost(data.board)" :to="boardConfigPath(data.board.id)" @edit="editLook" @copy="copy(data.board.id)" @remove="removal.open.value = true" />
    </template>
    <template #tools>
      <BoardTools v-model:search="search" :agent="filtered" :turns="turns" :awaiting="awaiting" :presets="data.board.presets" :preset="data.board.preset" :modified="data.board.modified" :busy="capacitating.busy.value"
                  :tab="tab" :tabs="tabs" :dense="dense" :problem="!!data.board.problem" :by-lot="byLot" @by-lot="toggleByLot" @set="setCapacity" @pause="setBoardPause" @apply="applyPreset" @tab="showTab" @fold="foldAll" @clear="noFilter" />
    </template>
    <BoardRemove v-if="!boardIsPost(data.board)" v-model:open="removal.open.value" v-model:typed="removal.typed.value" :board="data.board" :removal="removal.removal.value" :busy="removal.removing.busy.value" :error="removal.removing.failure.value || removal.reading.failure.value" @confirm="removal.remove" />
    <BoardEditLook v-model:open="looking" v-model:form="look" :icons="limits?.board.icons ?? []" :colors="limits?.board.colors ?? []" :busy="describing.busy.value" :error="describing.failure.value" @submit="b.describe" />
    <template v-if="tab === 'journal'">
      <BaseJournalToday v-if="digest" :digest="digest" :day="today" :clock="clock" :owner-to="ownerTo" />
      <BaseJournalRhythm v-if="digest" v-model:open="rhythmOpen" :digest="digest" :clock="clock" @day="goTo" />
      <BaseJournal v-model:who="who" :lines="lines" :more="more" :busy="journal.busy.value" :failure="journal.failure.value" :clock="clock" :scope="`board:${id}`" :digest="digest" :line-to="lineTo" :file-to="fileTo" :attachment-to="attachmentTo"
                   :empty="kinds.length ? $t('board.page.incidentsEmpty') : $t('board.page.journalEmpty')" @older="older">
        <template #filters><BoardJournalState v-model="at" :states="data.board.states" /><BaseJournalKinds v-model="kinds" /></template>
      </BaseJournal>
    </template>
    <BaseNotice v-else-if="data.board.problem" tone="bad" icon="i-lucide-file-warning" data-test="board-unreadable">{{ boardUnreadableText(data.board, tongue) }}</BaseNotice>
    <CardCloneRegion v-else-if="tab === 'clone'" :board="id" />
    <BoardDelivered v-else-if="tab === 'delivered'" :delivered="delivered.narrowed.value" :whole="delivered.delivered.value" :filter="delivered.filter.value" :failure="delivered.failure.value" :filtered="!!search.trim() || deliveredFiltered(delivered.filter.value)" :shape="shape" :axis="axis" :lens="lens" @shape="chooseShape" @axis="chooseAxis" @lens="lensOpened = true" @filter="delivered.setFilter" @clear="search = ''; delivered.clear()" />
    <BaseEmpty v-else-if="!b.cardsRead.value" data-test="board-reading">{{ $t('board.page.reading') }}</BaseEmpty>
    <template v-else>
      <BoardLotsStripRegion v-if="!boardIsPost(data.board)" v-model:lot="lot" :board="id" />
      <BaseNotice v-if="filtered && !count" tone="info" icon="i-lucide-users" data-test="board-no-agent-card">
        {{ search.trim() ? $t('board.page.noAgentMatch', { name: filtered.agent_name, search: search.trim() }) : $t('board.page.noAgentCard', { name: filtered.agent_name }) }}
        <button type="button" class="board-recruits__link" data-test="board-no-agent-all" @click="noFilter">{{ $t('board.page.seeAll') }}</button>
      </BaseNotice>
      <BaseNotice v-else-if="lot && !count" tone="info" icon="i-lucide-package" data-test="board-no-lot-card">
        {{ $t('board.page.noLotCard', { lot }) }}
        <button type="button" class="board-recruits__link" data-test="board-no-lot-all" @click="lot = ''">{{ $t('board.lotStrip.all') }}</button>
      </BaseNotice>
      <BaseNotice v-else-if="search.trim() && !count" tone="info" icon="i-lucide-search-x" data-test="board-no-match">{{ $t('board.page.noMatch', { search: search.trim() }) }}</BaseNotice>
      <BaseNotice v-if="!data.board.types.length" tone="info" icon="i-lucide-shapes" data-test="board-no-type">{{ $t('board.page.noType') }}</BaseNotice>
      <BaseNotice v-if="capacitating.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="board-capacity-error">{{ capacitating.failure.value }}</BaseNotice>
      <BaseNotice v-if="relaunching.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="board-relaunch-error">{{ relaunching.failure.value }}</BaseNotice>
      <BaseNotice v-if="lotting.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="board-lot-pick-error">{{ lotting.failure.value }}</BaseNotice>
      <BaseColumns :owed="pinned" :lanes="lanes" :columns="columns" :agents="handlers" :presence="tilePresence" :deposit-to="cardTabPath" :strays="strays" :splits="splits" :watched="veille.watchedByCard.value" :busy="relaunching.busy.value" :clock="clock" :folds="folds"
                   :card-to="cardTo" :session-to="sessionTo" :state-to="stateTo" @relaunch="relaunch" @reply="reply" @retell="retell" @decide="decide" @fold="fold" @fold-split="foldSplit" @keeper="veille.keeper" @agent="openAgent">
        <template #lane="{ lane }">
          <BoardLaneHead :lane="lane" :lot="data.board.lots.find((l) => l.name === lane.lot)" @fold="foldLane(lane.lot)" />
        </template>
        <template #mark="{ card }">
          <BoardLotMark v-if="card.lot" :lot="card.lot" :landed="data.board.lots.some((l) => l.name === card.lot && l.state === 'landed')" @filter="filterLot" />
          <BoardLotPick :card="card.id" :title="card.title" :lot="card.lot" :lots="data.board.lots" :busy="lotting.busy.value" @pick="(to: string) => b.setLot(card.id, to)" />
          <BoardRoutineMark v-if="card.routine" :label="boardRoutineLabel(routines, card.routine)" :to="boardRoutinesPath(id, card.routine)" />
        </template>
        <template #drain="{ column }">
          <BoardColumnDrain :drain="drained.drains.value.find((d) => d.column === column.id)" />
        </template>
        <template #limit="{ state }">
          <BoardStageMark :state="{ id: state, label: data.board.states.find((s) => s.id === state)?.label ?? state }" :steward="boardStewardFor(veille.stewards.value, state)" :face="markFace(state)" :presence="markPresence(state)" @open="openPost" />
          <BoardColumnLimit v-if="boardLimitedState(data.board.states, state)" :state="boardLimitedState(data.board.states, state)!" :line="stateLines[state]" :busy="capacitating.busy.value" @capacity="setStateCapacity" @pause="setStatePause" />
        </template>
        <template #start>
          <BoardNewType v-if="!data.board.types.length" v-model:open="typing" v-model:form="newType" :busy="asking.busy.value" :error="asking.failure.value" @submit="b.askType" />
          <BoardNewCard v-else v-model:open="open" v-model:form="newCard" :types="data.board.types" :states="data.board.states" :born="data.board.states.find((s) => s.start)?.label" :trigger="boardCardWord(data.board, tongue).new" :title="boardCardWord(data.board, tongue).new" :busy="adding.busy.value" :error="adding.failure.value" @submit="b.addCard">
            <template #last>
              <BoardTuningRegion v-if="cardType?.handler?.tunable" :tuning="newCard.tuning" :board="data.board.id" :type="cardType.id" @update:tuning="(v) => (newCard = { ...newCard, tuning: v })" />
            </template>
          </BoardNewCard>
          <BoardArm
            v-if="boardArmOffered(data.board)" v-model:open="armOpen" v-model:form="arming" :board="data.board.id" :pull="boardArmPullOffered(data.board)" :groups="data.board.issues"
            :armable="armable" :reading="reading.busy.value" :read-failure="reading.failure.value" :busy="armed.busy.value" :error="armed.failure.value" @read="b.readIssues(true)" @submit="b.arm"
          >
            <template #pull>
              <BoardArmPullRegion :board="data.board.id" :open="armOpen" @armed="armOpen = false; b.refresh()" />
            </template>
          </BoardArm>
        </template>
      </BaseColumns>
    </template>
    <template #rail>
      <BaseFold v-if="!data.board.problem" name="board-page-waiting" :title="$t('board.page.waiting')" icon="i-lucide-clock" :count="waiting.count || undefined" tone="warn" :count-label="boardAwaitingLabel(waiting.count, tongue)">
        <BoardLine :board="data.board.id" :fold="waiting" :clock="clock" />
      </BaseFold>
      <BaseFold v-if="!data.board.problem && gates.total" name="board-page-gates" :title="$t('board.page.gates')" icon="i-lucide-gavel" :count="gates.total">
        <BoardGates :gates="gates" @open="decide" />
      </BaseFold>
      <BoardRoutinesFold v-if="data.board.routines.length" :board="data.board.id" :routines="routines" :clock="clock" :busy="routining.busy.value" :failure="routining.failure.value" :chosen="routineChosen" @open="routineShown = $event" @run="run" @switch="switchRoutine" />
      <BaseFold v-if="!data.board.problem" name="board-page-stats" :title="$t('board.page.stats')" icon="i-lucide-chart-column">
        <BoardStatsFacts :stats="stats" />
        <p v-if="stats" class="board-fold-foot"><NuxtLink :to="`/boards/${data.board.id}/stats`" data-test="board-stats-stays">{{ $t('board.stays.link') }}</NuxtLink></p>
      </BaseFold>
      <BoardQualityRegion v-if="!data.board.problem" :board="data.board.id" />
      <BoardStewards :board="data.board" :stewards="veille.stewards.value" :states="data.board.states" :watch="veille.watch.value" :recruits="recruited.recruits.value" :at-work="atWork"
                     @open="openPost" @ghost="askGuard" />
      <BoardRail :detail="data" />
      <BaseFold v-if="tab !== 'journal'" v-model:open="journalOpen" name="board-page-journal" :title="$t('board.page.journal')" icon="i-lucide-scroll-text">
        <BaseJournal v-model:who="who" :lines="lines" :more="more" :busy="journal.busy.value" :failure="journal.failure.value" :clock="clock" :scope="`board:${id}`" :digest="digest" :line-to="lineTo" :file-to="fileTo" :attachment-to="attachmentTo"
                     :empty="kinds.length ? $t('board.page.incidentsEmpty') : $t('board.page.railEmpty')" @older="older">
          <template #filters><BoardJournalState v-model="at" :states="data.board.states" /><BaseJournalKinds v-model="kinds" /></template>
        </BaseJournal>
      </BaseFold>
    </template>
    <BoardSteward v-if="data.board.steward" v-model:open="talk.open.value" v-model:message="message" v-model:files="files" v-model:archived="talk.archived.value" :board="data.board" :steward="talk.session.value" :conversations="talk.conversations.value" :selected="talk.selected.value"
                 :fresh="talk.fresh.value" :tally="talk.tally.value" :shown="talk.shown.value" :send="send" :prefill="talk.prefill.value" :busy="evolving.asking.busy.value || talk.closing.busy.value" :failure="evolving.asking.failure.value || talk.closing.failure.value" :persona="stewardFace ?? talk.stewardPersona.value" :narrow="narrow"
                 :evolution="evolution" @pick="talk.pick" @begin="talk.begin" @close="talk.close" @retitled="b.refresh"
                 @ask-evolution="evolving.begin" @pick-evolution="evolving.pick" @asked="ask" @leave="evolving.leave" />
    <BoardStewardsPanel v-model:open="veille.open.value" v-model:view="veille.view.value" v-model:reason="veille.reason.value" v-model:relieved-keeper="veille.relieveName.value" :board="data.board" :entry="veille.current.value" :face="veille.current.value ? boardFaceOf(recruited.recruits.value, boardStewardAgent(veille.current.value)) : undefined" :states="data.board.states"
                       :keeper="veille.keeperName.value" :target="veille.target.value" :session="veille.session.value" :live="veille.live.value" :clock="clock"
                       :busy="veille.switching.busy.value || veille.relieving.busy.value" :failure="veille.switching.failure.value || veille.relieving.failure.value" :asking="veille.asking.value" :relief="veille.relieved.value"
                       @choose="veille.choose" @ask="askChange" @switch="veille.switchSteward" @confirming="veille.ask" @dismiss="veille.asking.value = ''" @relieve="veille.relieve" />
    <BoardRoutinePanel v-model:open="routineOpen" :board="data.board" :routine="routineOne" :states="data.board.states" :clock="clock" :busy="routining.busy.value" :failure="routining.failure.value" @run="run" @switch="switchRoutine" />
    <BoardAgentPanel v-model:open="recruited.open.value" v-model:tab="recruited.tab.value" :recruit="recruitedOne" :presence="boardPresence(atWork, recruited.agent.value)" :work="agentWork.work.value ?? null" :board="id" :card-to="cardTo" :session-to="sessionTo"
                     :title="recruited.title.value" :context="recruited.context.value" :conversations="recruited.conversations.value" :session="recruited.session.value"
                     :persona="recruitedFace" :agent-to="recruited.agent.value ? agentPath(recruited.agent.value) : ''" :send="tellRecruit"
                     :selected="recruited.selected.value" :fresh="recruited.fresh.value" :clock="clock"
                     :speech="$t('board.page.talkSpeech')" :start="$t('board.page.talkStart')"
                     @pick="recruited.pick" @begin="recruited.begin" @retitled="recruited.reload" />
  </AppPage>
  <AppPage v-else>
    <template v-if="shown && !error" #title><BaseMark :icon="boardIcon(shown)" :tint="shown.color" size="l" data-test="board-mark" />{{ shown.name }}</template>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ $t('board.page.notFound', { id }) }}</BaseNotice>
    <BaseEmpty v-else data-test="board-reading">{{ $t('board.page.reading') }}</BaseEmpty>
  </AppPage>
</template>
