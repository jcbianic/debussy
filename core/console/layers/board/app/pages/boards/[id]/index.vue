<script setup lang="ts">
import { BOARD_COMMANDS } from "../../../utils/boards";
import { boardGates, boardGateCards } from "../../../utils/boardGates";
import type { BoardTab } from "../../../utils/boardAddress";
import type { JournalAttachment, JournalLine } from "~/utils/journal";

definePageMeta({
  crumbs: [{ param: "id" }],
  commands: { page: BOARD_COMMANDS.page, list: [...BOARD_COMMANDS.list, ...CLONE_COMMANDS.list] },   // the clone's commands are given by its region, only while its tab is open
  reads: ({ params, query }) => {
    const id = String(params.id), read = boardReads();
    return [read.detail(id), read.cards(id, boardSearch(query), boardAgent(query), boardLot(query)), read.waiting(id), read.awaiting(id), read.stewards(id), read.recruits(id), limitsRead()];
  },
});
const route = useRoute();
const router = useRouter();
const tongue = useTongue();
const id = computed(() => String(route.params.id));
const { copy } = useNotify();
const search = ref(boardSearch(route.query));
const agent = ref(boardAgent(route.query));
const showTab = (t: BoardTab) => router.replace({ query: { ...boardTabQuery(t), ...boardSearchQuery(search.value), ...boardAgentQuery(agent.value), ...boardLotQuery(lot.value) } });
watch(search, (text) => router.replace({ query: { ...route.query, q: undefined, ...boardSearchQuery(text) } }));
watch(agent, (who) => router.replace({ query: { ...route.query, agent: undefined, ...boardAgentQuery(who) } }));
const lot = ref(boardLot(route.query));
watch(lot, (name) => router.replace({ query: { ...route.query, lot: undefined, ...boardLotQuery(name) } }));
const filterLot = (name: string) => { lot.value = lot.value === name ? "" : name; };
const b = useBoard(id, search, agent, lot);
provide(TILE_STEADY, b.steady);
const lotting = b.lotting;
const { data, error, routines, routining, runRoutine, switchRoutine, columns, strays, splits, count, openCards, openByLot, sought, looking, look, describing, editLook, turns, awaiting, pinned, toDecide, longest, waiting, capacitating, setCapacity, applyPreset, setBoardPause, stateLines, setStateCapacity, setStatePause, relaunching, newCard, open, adding, arming, armOpen, armable, reading, armed, newType, typing, asking } = b;
const cloned = computed(() => !!data.value?.clones.length);
const tab = computed(() => boardTab(route.query, cloned.value));
// What it delivered, in clusters by theme (ADR 0111): read only while its tab is shown.
// The release lens reads GitHub and the clone, outside the ledger: only once it is wanted (its filter opened, the axis on, or a `release=` in the address).
const lensOpened = ref(false);
const axis = computed(() => deliveredAxis(route.query));
const lensWanted = computed(() => tab.value === "delivered" && !data.value?.board.problem && (lensOpened.value || axis.value || deliveredFilter(route.query).releases.length > 0));
const releases = useBoardReleases(id, () => lensWanted.value);
const lens = computed(() => deliveredLens({ wanted: lensWanted.value, reading: releases.reading.value, failure: releases.failure.value, read: releases.releases.value }));
const delivered = useBoardDelivered(id, search, () => tab.value === "delivered" && !data.value?.board.problem, () => releases.releases.value);
const shape = computed(() => deliveredShape(route.query));
const chooseAxis = (on: boolean) => router.replace({ query: { ...route.query, axis: undefined, ...deliveredAxisQuery(on) } });
const chooseShape = (s: DeliveredShape) => router.replace({ query: { ...route.query, ...deliveredShapeQuery(s) } });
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
const routineShown = ref("");
const routineOne = computed(() => routines.value.find((r) => r.routine.id === routineShown.value));
const routineOpen = computed({ get: () => !!routineOne.value, set: (v: boolean) => { if (!v) routineShown.value = ""; } });
/** From a routine's panel to the cards that wait for the reader: the panel closes, the rail's « En attente » shows. */
const showWaiting = async () => { routineShown.value = ""; await nextTick(); asideShow(aside, "board-page-waiting"); };
const listed = useBoardList();
const shown = computed(() => data.value?.board ?? listed.boards.value.find((x) => x.id === id.value));
const removal = useBoardRemoval(id);   // « Supprimer »: a confirmation that asks for the board's name
const { limits } = useLimits();   // Nuxt waits for it before it draws; awaited here, what is read below would be asked only once it answered
const narrowed = () => !!search.value || !!agent.value || !!lot.value;
const { dense, folds, fold, foldSplit, foldAll } = useBoardFolds(id.value, () => splits.value, narrowed);
// The cards cut into lanes, one a lot (card 597): not offered on a post's board, which has no lots.
const { byLot, toggle: toggleByLot, lanes, foldLane } = useBoardLanes(id.value, () => ({ columns: columns.value, openByLot: openByLot.value, sought: sought.value }), () => (data.value && !boardIsPost(data.value.board) ? data.value.board.lots : undefined), () => pinned.value, narrowed);
useBoardSpot(cardPath, () => ({ columns: columns.value, strays: strays.value }), () => lanes.value, foldLane);   // a tile's « Suit 12 » makes the card it follows stand out
// Its journal: the lines of its cards, all of them or those written while a card was at one of its states.
const at = ref("");
const kinds = ref<readonly string[]>([]);   // the kinds kept (« Incidents »): beside the state, in the journal's tab and in the rail's
const journalOpen = ref(false);   // the rail's journal, folded: up to 500 lines a day are read and drawn only once it opens (or in its tab)
const journal = useJournal(() => `board:${id.value}`, { state: () => at.value, kinds: () => kinds.value, poll: true, shown: () => tab.value === "journal" || journalOpen.value });
const { who, lines, more, older, digest, goTo, rhythmOpen } = journal;
const now = useNow();
const clock = () => now.value;   // the page's clock for what it draws, a getter that does not change: each presenter draws again only when a time it says does
const today = computed(() => journalUtcDay(now.value));   // the day the glance says, which moves once a day
/** The Gates of its cards (544): which are receivable, which are held and by what; the core judged, the rail counts cards. */
const gates = computed(() => boardGates(boardGateCards(columns.value, strays.value)));
const lineTo = (l: JournalLine) => (journalOwner(l).kind === "card" ? cardPath({ id: Number(journalOwner(l).ref) }) : "");
const ownerTo = (owner: string) => (owner.startsWith("card:") ? cardPath({ id: Number(owner.slice(5)) }) : "");
const fileTo = (l: JournalLine) => cardArtifactUrl(Number(journalOwner(l).ref), l.id);
const attachmentTo = (l: JournalLine, f: JournalAttachment) => cardFileUrl(Number(journalOwner(l).ref), f.name);
// The columns draw the cards; the routes are named here: a card's page on its board, a session's by its id.
const cardTo = (card: { id: number }) => cardPath(card);
const stateTo = (state: string, inLot?: string) => (inLot === '' ? '' : boardStatePath(id.value, state, search.value, agent.value, inLot ?? lot.value));   // a function of the page, not an arrow of its template, which would be a new prop at each of its renders, and BaseColumns would draw every tile again
const sessionTo = (key: string) => sessionPath({ id: key });
const decide = (card: number) => navigateTo(cardPath({ id: card }));
const answering = useBoardAnswer(() => b.refresh());
const talk = useBoardSteward(data, b.refresh);
const narrow = useAside().narrow;
// The conversation of a lot's steward beside the board (card 637), from a lane's head or a chip of the strip.
// While its panel is docked, the page `needs` an infinite width: folding the navigation widens the page, which would else unfold the rail again.
const lotTalk = useBoardLotPanel(() => data.value?.board.lots ?? []);
const talkingLot = computed(() => data.value?.board.lots.find((l) => l.name === lotTalk.lot.value));
const evolving = talk.evolution;
const { boards: instanceBoards } = useBoardList();
const send = async (text: string, attached: File[]) => {
  if (evolving.mode.value === "card") return evolving.say(text, attached);
  await b.tell(text, attached, talk.target.value);
  await Promise.all([talk.told(), veille.refresh()]);
};
const tellRecruit = async (text: string) => { await recruited.tell(text); await veille.refresh(); };
const relaunch = async (card: number) => { await b.relaunch(card); await veille.refresh(); };
const reply = async (...a: Parameters<typeof answering.answer>) => { await answering.answer(...a); await veille.refresh(); };
const retell = async (...a: Parameters<typeof answering.retell>) => { await answering.retell(...a); await veille.refresh(); };
const run = async (...a: Parameters<typeof runRoutine>) => { await runRoutine(...a); await veille.refresh(); };
const message = ref("");
const files = ref<File[]>([]);
const ask = async () => { if (await evolving.ask(message.value, files.value)) { message.value = ""; files.value = []; } };
const evolution = computed(() => ({
  available: evolving.available.value, mode: evolving.mode.value, requests: evolving.requests.value, activity: evolving.activity.value, shown: evolving.shown.value, waiting: evolving.waiting.value,
  target: instanceBoards.value.find((x) => x.is_self)?.name ?? "",
}));
const recruited = useBoardRecruits(id, () => data.value?.board.updated_at ?? "", () => data.value?.board.bounded ?? true, () => data.value?.board.name ?? "");
// The drain of the columns that ask for it (the stays replay every journal; none when no column asks) and the clone's alert (git is asked): both once everything the page reads has answered.
const read = Promise.all([b.whole, readAnswered(recruited.ready), readAnswered(veille.ready)]);
const drained = useBoardDrains(id, () => columns.value.some((c) => c.drain), read);
const cloneAlert = useCardCloneAlert(id, cloned, read);
const tabs = computed(() => boardTabs(tongue.value, cloned.value && { alert: cloneAlert.value }));
const head = computed(() => (data.value ? boardHeadOf(data.value.board) : undefined));
const recruitedFace = computed(() => boardFaceOf(recruited.recruits.value, recruited.agent.value) ?? null);
const stewardFace = computed(() => (head.value ? boardFaceOf(recruited.recruits.value, head.value) : undefined));
const peek = ref("");
const peeked = useBoardAgentWork(id, peek);
const recruitedOne = computed(() => recruited.recruits.value.find((r) => r.agent === recruited.agent.value));
const agentWork = useBoardAgentWork(id, () => recruited.agent.value);   // the panel's work: the key of the peek's, so a hover then a click read once
const pills = computed(() => boardRecruitPills(recruited.recruits.value, head.value));
const moreAwait = computed(() => pills.value.more.some((r) => r.awaits));
const teamOpen = ref(false);
const atWork = veille.atWork;
const working = computed(() => (atWork.value ? recruited.recruits.value.filter((r) => atWork.value!.includes(r.agent)).length : null));
const handlers = computed(() => Object.fromEntries(recruited.recruits.value.map((r) => {
  const presence = boardPresence(atWork.value, r.agent);
  return [r.agent, { id: r.agent, name: r.agent_name, has_face: r.has_face, state: boardPresenceText(presence, tongue.value), presence }];
})));
const tilePresence = computed(() => ({ working: boardPresenceText("working", tongue.value), quiet: boardPresenceText("quiet", tongue.value) }));
const stewardPresence = computed(() => (head.value ? boardPresence(atWork.value, head.value) : undefined));
const filterTo = (who: string) => { teamOpen.value = false; agent.value = boardAgentFilter(agent.value, who); if (agent.value && tab.value !== "cards") showTab("cards"); };
const filtered = computed(() => recruited.recruits.value.find((r) => r.agent === agent.value) ?? (agent.value ? { agent: agent.value, agent_name: agent.value, has_face: false, cards: count.value } : undefined));
const noFilter = () => { agent.value = ""; };
const { t } = useI18n();
const askGuard = () => talk.start(t("board.page.askGuard"));
const askChange = () => { veille.open.value = false; talk.open.value = true; };
const cardType = computed(() => (data.value?.board.types ?? []).find((ty) => ty.id === newCard.value.type) ?? data.value?.board.types[0]);
const openAgent = (agent: string) => { teamOpen.value = false; if (!agent || agent === head.value) talk.open.value = true; else recruited.show(agent); };
const markAgent = (state: string) => { const m = boardStewardFor(veille.stewards.value, state); return m ? boardStewardAgent(m) : ""; };
const markFace = (state: string) => boardFaceOf(recruited.recruits.value, markAgent(state));
const markPresence = (state: string) => boardPresence(atWork.value, markAgent(state));
const openPost = (key: string, by = "") => veille.show(key, by);
// Its commands' acts (ADR 0031; its meta declares them): the steward's panel (`s`, shown or hidden) and the team (`e`), the previous and the next conversation: the Steward's while its panel is open with two or more, else the next lot's while a lot's is open.
useCommands(() => boardActs({
  steward: data.value?.board.steward ? () => { talk.open.value = !talk.open.value; } : undefined,
  team: recruited.recruits.value.length ? () => { teamOpen.value = !teamOpen.value; } : undefined,
  step: talk.open.value ? (talk.walkable.value.length > 1 ? talk.step : undefined) : lotTalk.step.value,
  axis: tab.value === "delivered" && shape.value === "network" ? () => chooseAxis(!axis.value) : undefined,
  remove: data.value && !boardIsPost(data.value.board) ? () => { removal.open.value = true; } : undefined,
}));
// What draws the page's geometry (the board, its team's faces, the columns' marks) is awaited before the first draw, the browser's too: a navigation keeps the page it leaves, under Suspense, until this one is whole, so nothing arrives after the rail. The journal and what is delivered sit behind a tab or a fold: the server alone waits for them.
await Promise.all([b.ready, recruited.ready, veille.ready]);
if (import.meta.server) await Promise.all([journal.ready, delivered.settled]);
useHead({ title: computed(() => `${shown.value?.name ?? id.value}`) });
</script>

<template>
  <AppPage v-if="data" :rail-label="$t('board.one')" :needs="lotTalk.docked.value ? Infinity : columnsNeed(columns.length)">
    <template #title><BaseMark :icon="boardIcon(data.board)" :tint="data.board.color" size="l" data-test="board-mark" /><span class="board-title" :title="data.board.name">{{ data.board.name }}</span><BoardAbout :text="data.board.description" /><BasePill v-if="openCards" class="board-open num" data-test="board-open-count" :title="$t('board.page.openCards', { n: openCards })">{{ $t('board.page.open', { n: openCards }) }}</BasePill></template>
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
      <BoardEvolveRegion :id="data.board.id" v-slot="{ evolution: gesture, opened, begin }" :name="data.board.name" :post="boardIsPost(data.board)">
        <BoardMore :configurable="!boardIsPost(data.board)" :removable="!boardIsPost(data.board)" :to="boardConfigPath(data.board.id)" :with-team="recruited.recruits.value.length > 0" :arm-text="boardArmPlace(data.board) === 'menu' ? boardArmText(data.board, tongue) : ''" :evolution="gesture" @team="teamOpen = true" @arm="armOpen = true" @edit="editLook" @copy="copy(data.board.id)" @remove="removal.open.value = true" @opened="opened" @evolve="begin" />
      </BoardEvolveRegion>
    </template>
    <template #tools>
      <BoardTools v-model:search="search" :agent="filtered" :turns="turns" :awaiting="awaiting" :presets="data.board.presets" :preset="data.board.preset" :modified="data.board.modified" :busy="capacitating.busy.value"
                  :tab="tab" :tabs="tabs" :dense="dense" :problem="!!data.board.problem" :by-lot="byLot" @by-lot="toggleByLot" @set="setCapacity" @pause="setBoardPause" @apply="applyPreset" @tab="showTab" @fold="foldAll" @clear="noFilter" />
    </template>
    <div class="board-dock" :data-docked="lotTalk.docked.value || undefined">
      <div class="board-dock__page">
      <BoardRemove v-if="!boardIsPost(data.board)" v-model:open="removal.open.value" v-model:typed="removal.typed.value" :board="data.board" :removal="removal.removal.value" :busy="removal.removing.busy.value" :error="removal.removing.failure.value || removal.reading.failure.value" @confirm="removal.remove" />
      <BoardArm
        v-if="boardArmPlace(data.board)" v-model:open="armOpen" v-model:form="arming" :board="data.board.id" :pull="boardArmPullOffered(data.board)" :groups="data.board.issues"
        :armable="armable" :reading="reading.busy.value" :read-failure="reading.failure.value" :busy="armed.busy.value" :error="armed.failure.value" @read="b.readIssues(true)" @submit="b.arm"
      >
        <template #pull>
          <BoardArmPullRegion :board="data.board.id" :open="armOpen" @armed="armOpen = false; b.refresh()" />
        </template>
      </BoardArm>
      <BoardEditLook v-model:open="looking" v-model:form="look" :icons="limits?.board.icons ?? []" :colors="limits?.board.colors ?? []" :busy="describing.busy.value" :error="describing.failure.value" @submit="b.describe" />
      <template v-if="tab === 'journal'">
        <BaseJournalToday v-if="digest" :digest="digest" :day="today" :clock="clock" :owner-to="ownerTo" />
        <BaseJournalRhythm v-if="digest" v-model:open="rhythmOpen" :digest="digest" :clock="clock" @day="goTo" />
        <BaseJournal v-model:who="who" :lines="lines" :more="more" :busy="journal.busy.value" :failure="journal.failure.value" :clock="clock" :scope="`board:${id}`" :digest="digest" :line-to="lineTo" :file-to="fileTo" :attachment-to="attachmentTo"
                     :empty="kinds.length ? $t('shell.journal.kinds.none') : $t('board.page.journalEmpty')" @older="older">
          <template #filters><BoardJournalState v-model="at" :states="data.board.states" /><BaseJournalKinds v-model="kinds" /></template>
        </BaseJournal>
      </template>
      <BaseNotice v-else-if="data.board.problem" tone="bad" icon="i-lucide-file-warning" data-test="board-unreadable">{{ boardUnreadableText(data.board, tongue) }}</BaseNotice>
      <CardCloneRegion v-else-if="tab === 'clone'" :board="id" />
      <BoardDelivered v-else-if="tab === 'delivered'" :delivered="delivered.narrowed.value" :whole="delivered.delivered.value" :filter="delivered.filter.value" :failure="delivered.failure.value" :filtered="!!search.trim() || deliveredFiltered(delivered.filter.value)" :shape="shape" :axis="axis" :lens="lens" @shape="chooseShape" @axis="chooseAxis" @lens="lensOpened = true" @filter="delivered.setFilter" @clear="search = ''; delivered.clear()" />
      <BaseEmpty v-else-if="!b.cardsRead.value" data-test="board-reading">{{ $t('board.page.reading') }}</BaseEmpty>
      <template v-else>
        <BoardLotsStripRegion v-if="!boardIsPost(data.board)" v-model:lot="lot" :board="id" :talking="lanes ? undefined : lotTalk.shown.value" @talk="lotTalk.toggle" />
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
            <BoardLaneHead :lane="lane" :lot="data.board.lots.find((l) => l.name === lane.lot)" :talking="lotTalk.shown.value === lane.lot" @fold="foldLane(lane.lot)" @talk="lotTalk.toggle" />
          </template>
          <template #mark="{ card }">
            <BoardLotMark v-if="card.lot" :lot="card.lot" :state="data.board.lots.find((l) => l.name === card.lot)?.state" @filter="filterLot" />
            <BoardLotPick :card="card.id" :title="card.title" :lot="card.lot" :lots="data.board.lots" :busy="lotting.busy.value" @pick="(to: string) => b.setLot(card.id, to)" />
            <BoardRoutineMark v-if="card.routine" :label="boardRoutineLabel(routines, card.routine)" :to="boardRoutinesPath(id, card.routine)" :issue="card.picked_by ? card.issue : 0" />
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
            <UButton v-if="boardArmPlace(data.board) === 'column'" icon="i-lucide-git-pull-request-arrow" :label="boardArmText(data.board, tongue)" color="neutral" variant="outline" data-test="board-arm" @click="armOpen = true" />
          </template>
        </BaseColumns>
      </template>
      </div>
      <BoardLotTalkPanel v-if="!boardIsPost(data.board)" v-model:open="lotTalk.open.value" :board="id" :name="lotTalk.lot.value" :state="talkingLot?.state" :docked="!narrow" :autofocus="lotTalk.autofocus.value" :opener="lotTalk.opener.value" />
    </div>
    <template #rail>
      <BaseFold v-if="!data.board.problem" name="board-page-waiting" :title="$t('board.page.waiting')" icon="i-lucide-clock" :count="waiting.count || undefined" tone="warn" :count-label="boardAwaitingLabel(waiting.count, tongue)">
        <BoardLine :board="data.board.id" :fold="waiting" :clock="clock" />
      </BaseFold>
      <BaseFold v-if="!data.board.problem && gates.total" name="board-page-gates" :title="$t('board.page.gates')" icon="i-lucide-gavel" :count="gates.total">
        <BoardGates :gates="gates" @open="decide" />
      </BaseFold>
      <BoardRoutinesFold v-if="data.board.routines.length" :board="data.board.id" :routines="routines" :clock="clock" :busy="routining.busy.value" :failure="routining.failure.value" :chosen="routineChosen" @open="routineShown = $event" @run="run" @switch="switchRoutine" />
      <BaseFold v-if="!data.board.problem" name="board-page-stats" :title="$t('board.page.stats')" icon="i-lucide-chart-column">
        <BoardStatsRegion :board="data.board.id" @asked="b.asked" />
      </BaseFold>
      <BoardQualityRegion v-if="!data.board.problem" :board="data.board.id" />
      <BoardStewards :board="data.board" :stewards="veille.stewards.value" :states="data.board.states" :watch="veille.watch.value" :recruits="recruited.recruits.value" :at-work="atWork"
                     @open="openPost" @ghost="askGuard" />
      <BoardRail :detail="data" />
      <BaseFold v-if="tab !== 'journal'" v-model:open="journalOpen" name="board-page-journal" :title="$t('board.page.journal')" icon="i-lucide-scroll-text">
        <BaseJournal v-model:who="who" :lines="lines" :more="more" :busy="journal.busy.value" :failure="journal.failure.value" :clock="clock" :scope="`board:${id}`" :digest="digest" :line-to="lineTo" :file-to="fileTo" :attachment-to="attachmentTo"
                     :empty="kinds.length ? $t('shell.journal.kinds.none') : $t('board.page.railEmpty')" @older="older">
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
    <BoardRoutinePanel v-model:open="routineOpen" :board="data.board" :routine="routineOne" :states="data.board.states" :clock="clock" :busy="routining.busy.value" :failure="routining.failure.value" :waiting="waiting.count" @run="run" @switch="switchRoutine" @waiting="showWaiting" />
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
