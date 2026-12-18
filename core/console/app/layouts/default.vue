<script setup lang="ts">
// The front's composition root: the only part of the shell that knows the bricks (it holds the floating panels they open from any page: the new-card button). It composes their navigation, resolves the crumbs the page declares
// (definePageMeta({ crumbs })), holds the shell's state (fold, drawer, palette, style and mode, rail's panel) and passes it as props. Adding a brick: its layer in
// layers/, and its navigation entry below when it has one, in the section it belongs to (a card is seen in its board; the list of every card is a tab of Observabilité). Its pages draw themselves in AppPage. The Observabilité page (the shell's: a tab per brick that has something to watch) has its
// own; the instance (ADR 0015) and the account (ADR 0020) are links at the foot, the instance first, then the appearance. And the keyboard
// (ADR 0031): every place to go (the sidebar's entries, the tabs of Observabilité, the pages apart), the console's gestures and the page's own
// commands, with the shortcuts the instance chooses (`[shortcuts]` of its debussy.toml, read again on each navigation: they apply without
// a restart), bound here once for the whole console; the palette (⌘K, ?, the header's button) lists them, the Raccourcis page edits them.
import type { Component } from "vue";
import type { HomeReads } from "~/utils/home";
import { libraryFilterOf } from "~/utils/libraryFilter";
import { demandAgents, type DemandAgent } from "~/utils/demand";

const { t } = useI18n();
const { director: who } = useDirectorSpeaker();   // the badge's Director: their name and image in the header (ADR 0107)
const { extensionNav } = useAppConfig();   // the entries the extensions' layers declare, shown once the instance reports them loaded
const boardsNav = useBoardNav();   // a board defined, an entry each
const planNav = usePlanNav();   // Planification, under the Home: what waits to be sorted is its badge
const operationNav = [useAgentNav(), useLibraryNav(), useObservabilityNav()];   // an entry each
const sections = computed<NavSection[]>(() => [   // the sidebar's groups, each under a header: the boards, then what the instance runs on (the Steward closes it)
  { id: "home", items: [homeEntry(hand.value, tongue.value), ...extensionEntries(extensionNav, about.value?.extensions, tongue.value), planNav.value] },   // the hand: the band's on the Home, counted off it (`homeHandOff`)
  { id: "boards", label: t("shell.sidebar.boards"), items: boardsNav.value.items },
  { id: "operation", label: t("shell.sidebar.operation"), items: [...operationNav.map((b) => b.value), { ...INSTANCE_STEWARD_NAV, label: t("instance.steward") }] },
]);

provide(MENTIONS, useMentions());   // what every composer suggests after `@` (agents) and `#` (cards)
provide(REWORD, useReword());   // what every composer asks to have a draft reworded (ADR 0081)
const resumeBoard = useBoardResume();   // a paused board offers to resume from the sidebar
const instanceLink = useInstanceNav();   // the instance's link, at the very bottom of the sidebar
const extensionsNav = computed(() => extensionsAlert({ ...EXTENSIONS_NAV, label: t("instance.extensions") }, about.value?.extensions ?? [], tongue.value));   // the pages apart say their name in the reader's language
const shortcutsPage = computed(() => ({ ...SHORTCUTS_PAGE, label: t("instance.shortcutsTitle") }));
const accountPage = computed(() => ({ ...ACCOUNT_PAGE, label: t("account.title") }));
const route = useRoute();
const crumbNames = useCrumbNames();   // what a page calls a value of its route (useCrumbName)
const trail = useCrumbTrail();   // the trail a page draws itself (useCrumbs), for its own path only
const homeCrumbs = useSessionHomeCrumbs(() => (route.name === "observability-sessions-key" ? String(route.params.key) : ""));   // a session of a card: Board › Carte › Session
const tongue = useTongue();
const here = computed(() => navPath(route.path, trail.value));   // where the sidebar reads the page: a card is in its board
const crumbs = computed(() => shapeCrumbs(trail.value?.path === route.path ? trail.value.crumbs : homeCrumbs.value ?? resolveCrumbs(route.meta.crumbs, route.params, crumbNames.value, tongue.value), tongue.value));

const { palette: colours, palettes, style, styles, curtain, curtains, loadPulled } = useAppearance();   // not `palette`: that is the commands' (⌘K)
const { mode, modes } = useMode();
const reducedMotion = useReducedMotion();
const { language, languages } = useLanguage();
const drawer = useNavDrawer();
useWindowWidth();   // the room a page has, told to the next draw (card 532)
const aside = useAsideDrawer();
const { folded: collapsed, toggle } = useSidebar(() => route.meta.wide === true);   // folded by the Director's choice or for the page's room (`definePageMeta({ wide })`, read from the route: the page's setup comes after this render)
// What the shell reads for one page alone is polled while that page is shown (read once, then again when it comes back): the Home's, the Observabilité tabs' badges.
const onHome = () => route.path === "/";
const onObservability = () => route.path.startsWith("/observability");
// The Library's eight lists are read here, once on each arrival on one of its views (the route's meta, never its path or its query), so that a tab's click reads nothing; each layer reads its own, the tabs wear their counts, and a page that acted tells `changed`.
const onLibrary = () => !!route.meta.library;
const libraryTerm = () => libraryFilterOf(route.query).q;   // the term in the address narrows the tallies, a computation: it reads nothing again
const agentLibrary = useAgentLibrary(onLibrary, libraryTerm);
const libraryReads = [agentLibrary, useBoardLibraryTally(onLibrary, libraryTerm), useInstanceSkinsTally(onLibrary, libraryTerm)];
provideLibraryBar({ tallies: Object.assign({}, ...libraryReads.map((r) => r.tallies)), sources: () => agentLibrary.sources.value?.map((s) => s.source), changed: () => Promise.all(libraryReads.map((r) => r.refresh())) });   // the sources plugged, as the selector of the bar and the address's `?source=` know them
provideObservabilityCounts({ [tk("session.title")]: useSessionRunning(), [tk("card.title")]: useCardCount(onObservability), [tk("agent.assignments")]: useAssignmentCount(onObservability), [tk("queue.title")]: useQueueRunning(onObservability) });   // the badges of the Observabilité tabs, whichever tab is shown
provideOwners({ card: cardOwner, board: boardOwner });   // how a mission shows whom it works for: the agent layer names no brick, the layout gives it theirs
const { host, error: hostError } = useHost();   // the header's card: the machine at a glance, its measures in a popover
const { capacity, error: capacityError } = useSessionCapacity();   // the header's card: the runs going over the cap, and its setting in a popover
const ceilings = useSessionCeilings();
const steward = useInstanceSteward();   // the header's steward pill: the subjects (the page Instance's read, shared) and the persona on duty
const quotaQueued = computed(() => steward.upkeep.value?.attention.find((a) => a.kind === "quota")?.count ?? 0);   // the cards in line for a closed quota, which the instance says
const { providers } = useAccountProviders();   // the providers the instance added: the card draws only their quotas (none, no card)
const vibeQuota = useAccountQuota({ harness: "vibe" }).quota;   // Mistral Vibe's month as last read, with no probe at each page (the header's pill and popover; the Compte page reads it at Mistral and shares it)
const { quota, reload: reloadQuota, pace, relaunch, measuring: relaunching, tried, refusedAt, dismiss } = useAccountQuota({ look: true, queued: quotaQueued });
provide(QUOTA_RESET, computed(() => quota.value?.closed?.until ?? ""));   // the cards cut by the quota say when their handler resumes
const { account, reload: readAccount, logout, leaving, logoutFailure } = useAccount({ immediate: false });   // read when the quota's popover opens
const leave = () => logout().then(() => reloadQuota());   // the header's card: the account's quota, read again by the probe when it is stale
// The header's pill, on every page: which Debussy runs and whether it lags (the gateway checks on its own), its check and its update;
// and whom the console runs for: the brand, the tab's title and its favicon are the instance's (Debussy's when it runs bare).
const { about, update, check, checking, failure, apply, applying, applyFailure } = useInstance();
const now = useNow();
const instanceDraft = useInstanceDraft(() => about.value?.instance?.id ?? "");   // the header's « Publier (N) »: what waits in the instance's draft, and the publication it asks
const { restart: restartInstance, restartFailure } = useInstanceUpkeep();   // the pill's « Redémarrer »: what the alignment says only a restart applies
const awaiting = useCardsAwaiting(onHome);   // the Home's, with the readings above and the upkeep's attention: the shell names no brick, so the layout hands them over
const stats = useCardStats(onHome);   // the Home's boards, one line each: one call, whatever the number of boards
const conversations = useInstanceConversations();   // the Home's threads: the instance's conversations, one call; read on every page since the rail and the tab's title count those at the Director's hand (a read of the ledger alone, on `/changes`)
const awaitingOff = useBoardAwaiting();   // the cards that await, from the counts the sidebar reads: the hand away from the Home
const hand = computed(() => (onHome() && !home.loading.value ? home.hand.value : homeHandOff(awaitingOff.value, conversations.conversations.value, now.value)));
const { boards } = useBoardList();
const threadBoards = computed(() => homeThreadBoards(boards.value).map((b) => b.id));   // the instance's own board and the post boards: their cards are threads
const cardThreads = useCardsOfBoards(() => threadBoards.value, onHome);   // the Home's learnings and requests: one call per board
const pile = useThreadPile({ threads: () => home.threads.value, keep: onHome });   // the panel a click on a thread opens, and the suite it steps through: which thread is shown, its place, the drafts
const thread = useSessionThread(() => (pile.open.value ? pile.current.value?.session ?? "" : ""));   // the conversation read, and replied to by the door of its kind when the thread is at the Director's hand
const panelled = computed(() => pile.current.value);
const resumeOnHome = async (id: string) => { await resumeBoard(`board-${id}`); await stats.refresh(); };   // the sidebar's act, then the lines read again
const refreshThreads = () => Promise.all([conversations.refresh(), cardThreads.refresh(), awaiting.refresh()]);
const { agents: agentApi } = useAssignmentsApi();
const demandOptions = shallowRef<DemandAgent[]>([]);   // the agents a learning may be asked of: read once, when the dialog is first opened (the gateway reads their files)
const demand = useHomeDemand({ boards, instance: computed(() => !!about.value?.instance), agents: demandOptions, refresh: refreshThreads });
const openDemand = async () => {
  if (!demandOptions.value.length) demandOptions.value = await agentApi().then((l) => demandAgents(l.agents, tongue.value)).catch(() => []);
  demand.show();
};
// `steward.ready` is awaited below: no upkeep after it is a read that failed
const homeReads: HomeReads = {
  cards: computed(() => awaiting.data.value?.cards), cardsError: awaiting.error, answered: computed(() => awaiting.data.value?.answered), refresh: awaiting.refresh,   // the cards that await, and the answers given
  lines: stats.lines, linesError: stats.error, resumeBoard: resumeOnHome, boards,   // the boards, one line each
  conversations: conversations.conversations, conversationsError: conversations.error, cardThreads: computed(() => cardThreads.data.value ?? undefined),
  openThread: (th, from) => pile.show(th, from), held: pile.held, refreshThreads, openDemand, fresh: demand.fresh,   // the threads: the conversations, the cards of the thread boards, the panel and « + Demande »
  setup: resolveComponent("InstanceSetupRegion") as Component,   // the setup region the Home draws in place of the new instance's block (ADR 0117)
  upkeep: computed(() => steward.upkeep.value ?? null), capacity, capacityError, host, hostError, quota, relaunch: () => { relaunch(quotaQueued.value); }, relaunching, refusedAt,   // what the instance runs on
};
provideHome(homeReads);
const home = useHome(homeReads);   // its doors, for the panel's reply: the Home's page takes the same reads
const closePanel = async (outcome: "done" | "dropped") => { const th = panelled.value; if (th && (await closeThenReframe(th.key, () => home.close(th, outcome), browserThreadsEnv()))) pile.closed(th.key, outcome); };   // the next thread is shown once the conversation is closed (the end of the pile after the last): a refusal keeps the thread, with its toast
const tellPanel = async () => { const th = panelled.value; if (th && pile.draft.value.trim() && (await home.reply(th, pile.draft.value.trim()))) { pile.draft.value = ""; pile.replied(th.key); } };
const stamp = useInstanceIconStamp();
const brand = computed(() => instanceBrand(about.value, stamp.value));
const favicon = computed(() => instanceFaviconUrl(about.value?.instance, stamp.value));
useHead(() => {   // a getter: what the title says of the hand (read here, so that the head is made again when it moves) is tracked
  const [named, waiting] = [about.value, hand.value];
  return { titleTemplate: (title) => instanceTitle(title, named, waiting), link: [{ key: "icon", rel: "icon", type: "image/svg+xml", href: favicon.value }] };
});

const palette = usePalette();
const typed = ref("");   // what the palette's field holds: the cards it finds are asked of the gateway (useCardSearch)
const { cards: found, answered } = useCardSearch(typed);
watch(palette, (shown) => { if (!shown) typed.value = ""; });   // closed: the next opening starts from an empty field
const overlays = useOverlays();   // what the extensions' layers draw over the page (none, unless an extension is on)
const evolution = useEvolutionDialog(() => "instance");   // the palette's « Demander une évolution » (ADR 0101), asked from the instance; absent without a board of its own
const hubOpen = ref(false);   // the hub (« Le lac : où aller », g l, Appearance's button): the waiting screen over the page, each place to go on a thing of the lake
watch(() => route.fullPath, () => (hubOpen.value = false));   // a sign followed, or a key that goes elsewhere: the page it reaches is shown
const fab = useBoardFab();   // the floating button that puts a card on any board (the command `newCard` opens it)
const { shortcuts } = useInstanceShortcuts({ follow: true });
const observabilityTabs = useObservabilityTabs();
const observability = computed(() => observabilityTabs.value.map((tab) => ({ ...tab, label: t("shell.observabilityTab", { tab: tab.label }), icon: OBSERVABILITY_NAV.icon })));
const parent = computed(() => parentPath(crumbs.value));
const { bound, catalogue, run } = useKeymap({
  destinations: () => [...navItems(sections.value), ...boardsNav.value.apart, ...observability.value, instanceLink.value, extensionsNav.value, shortcutsPage.value, accountPage.value],
  acts: (page) => ({
    palette: () => (palette.value = !palette.value),   // ⌘K closes it too (in its field, ? is a letter)
    newCard: fab.targets.value.length ? () => (fab.open.value = true) : undefined,
    "draft.publish": instanceDraft.command.value,
    "evolution.ask": evolution.available.value ? () => (evolution.open.value = true) : undefined,
    hub: () => (hubOpen.value = !hubOpen.value),
    search: focusSearch,
    up: parent.value ? () => void navigateTo(parent.value!) : undefined,
    sidebar: () => (drawer.narrow.value ? (drawer.open.value = !drawer.open.value) : toggle()),
    "thread.next": pile.open.value ? (pile.place.value?.next ? () => pile.step(1) : undefined) : page["thread.next"],   // j / k only while the panel reads a thread and the step is possible; from the end of the pile, k goes back to the last thread left
    "thread.prev": pile.open.value ? (pile.place.value?.prev || (pile.end.value && pile.left.value) ? () => pile.step(-1) : undefined) : page["thread.prev"],
    rail: aside.owner.value ? () => (aside.narrow.value ? (aside.open.value = !aside.open.value) : asideToggle(aside)) : undefined,
  }),
  chosen: () => shortcuts.value?.chosen,
});
provideKeyboard({ bound, catalogue });   // the pages read the keymap and the catalogue (useKeyboard)
// What the sidebar and the header draw of the keymap, made when it moves: the layout is drawn again every second (`now`), and a list made in
// the template would be a new one each time, drawing the whole sidebar again for nothing.
const keyedSections = computed(() => sections.value.map((s) => ({ ...s, items: navWithKeys(s.items, bound.value) })));
const footLinks = computed(() => navWithKeys([instanceLink.value, extensionsNav.value], bound.value));
// Where the sidebar's entries hang on the lake (utils/hub.ts): a board each on the right bank; the steward and the extensions' pages wait on the shore with the foot's links.
const HUNG: Record<string, Landmark> = { home: "house", plan: "moon", library: "peaks", observability: "boat", organisation: "heron" };
const hub = computed(() => hubOf(keyedSections.value, footLinks.value, (item, section) => (section.id === "boards" ? "bank" : HUNG[item.id])));
const foldKeys = computed(() => commandKbds(bound.value, "sidebar"));
const pileKeys = computed(() => ({ prev: bound.value.find((c) => c.id === "thread.prev")?.keys ?? [], next: bound.value.find((c) => c.id === "thread.next")?.keys ?? [] }));   // the arrows' tooltips: the keys bound now
const paletteKeys = computed(() => commandKbds(bound.value, "palette"));
// The curtain draws the scene the browser kept: fed here on each load (the instance's scene, read in the browser; its name and Debussy), read by the door too.
const { scene: curtainScene } = useInstanceCurtain();
const kept = useCurtain(() => ({ scene: curtainScene.value, name: about.value ? (about.value.instance?.name ?? null) : undefined, version: about.value?.debussy, language: language.value }));
const reach = useReachable();   // the curtain: the server out of reach (a restart, an update), until it answers
await steward.ready;
await settledReads();   // what the header and the sidebar draw is read before the server draws it, so that the browser hydrates onto the same text
</script>

<template>
  <div class="shell" :data-collapsed="collapsed || undefined">
    <a href="#main" class="shell__skip">{{ t('shell.skip') }}</a>
    <AppSidebar :sections="keyedSections" :brand="brand" :path="here" :collapsed="collapsed" :narrow="drawer.narrow.value" :open="drawer.open.value"
                :fold-keys="foldKeys" @toggle="toggle" @close="drawer.open.value = false" @resume="resumeBoard">
      <template #foot>
        <AppRailLink :item="footLinks[0]!" :path="here" :collapsed="collapsed && !drawer.narrow.value" />
        <AppRailLink :item="footLinks[1]!" :path="here" :collapsed="collapsed && !drawer.narrow.value" />
        <AccountLink :current="route.path.startsWith('/account')" :collapsed="collapsed && !drawer.narrow.value" />
        <AppAppearance v-model:palette="colours" v-model:style="style" v-model:curtain="curtain" v-model:mode="mode" v-model:language="language" :curtains="curtains" :populated="hubOpen" :reduced="reducedMotion" :palettes="palettes" :styles="styles" :modes="modes" :languages="languages" :collapsed="collapsed && !drawer.narrow.value" @open="loadPulled" @toggle="hubOpen = !hubOpen" />
      </template>
    </AppSidebar>
    <div v-if="drawer.open.value" class="shell__scrim" aria-hidden="true" @click="drawer.open.value = false" />
    <div class="shell__col" :inert="drawer.open.value || undefined">
      <AppHeader :crumbs="crumbs" :narrow="drawer.narrow.value" :open="drawer.open.value" :aside="aside.owner.value !== 0 && aside.narrow.value" :aside-open="aside.open.value"
                 :palette-keys="paletteKeys" :director="directorVoice(who)" @open="drawer.open.value = true" @aside="aside.open.value = true" @palette="palette = true">
        <template #tools>
          <SessionCapacityPill :capacity="capacity ?? null" :ceilings="ceilings.ceilings.value ?? null" :busy="ceilings.busy.value" :error="ceilings.failure.value" @set="ceilings.set" @reset="ceilings.reset" />
          <HostCard :host="host ?? null" />
          <AccountQuotaCard :providers="providers ?? []" :quota="quota" :vibe="vibeQuota" :now="now" :account="account ?? null" :leaving="leaving" :failure="logoutFailure" :queued="quotaQueued" :relaunching="relaunching" :tried="tried" @open="readAccount()" @logout="leave" @pace="pace" @relaunch="relaunch(quotaQueued)" @settled="dismiss()" />
          <InstanceStewardPill v-model="steward.draft.value" v-model:files="steward.files.value" :sessions="steward.sessions.value" :persona="steward.persona.value" :busy="steward.starting.value"
                              :failure="steward.startFailure.value" :now="now" @start="steward.start" />
          <InstanceDraftPill v-model:open="instanceDraft.open.value" :draft="instanceDraft.draft.value ?? null" :state="instanceDraft.state.value" :force="instanceDraft.force.value" :publishing="instanceDraft.publishing.value" :failure="instanceDraft.failure.value || restartFailure"
                             @publish="instanceDraft.publish" @restart="restartInstance" />
          <InstanceRepositoryRegion />
          <InstanceUpdatePill :about="about ?? null" :update="update" :upkeep="steward.upkeep.value ?? null" :now="now" :checking="checking" :check-error="failure" :applying="applying"
                              :apply-error="applyFailure" @check="check" @apply="apply" />
        </template>
      </AppHeader>
      <main id="main" class="shell__main"><slot /></main>
    </div>
    <BoardNewCardFab v-model:open="fab.open.value" v-model:board="fab.board.value" v-model:form="fab.form.value" :boards="fab.targets.value" :busy="fab.adding.busy.value"
                     :error="fab.adding.failure.value" @submit="fab.add" />
    <BaseAskEvolutionDialog v-model:open="evolution.open.value" v-model:message="evolution.message.value" v-model:files="evolution.files.value" from="instance" :from-name="displayName(about)" :target="evolution.target.value"
                            :busy="evolution.busy.value" :failure="evolution.failure.value" @asked="evolution.submit" />
    <HomeDemand v-model:open="demand.open.value" v-model:form="demand.form.value" :choices="demand.choices.value" :boards="demand.boards.value" :agents="demand.agents.value" :busy="demand.busy.value" :error="demand.failure.value" @submit="demand.submit" />
    <SessionThread v-model:open="pile.open.value" :title="pile.end.value ? (pile.left.value ? t('shell.home.threads.pile.end.rest') : t('shell.home.threads.pile.end.empty')) : panelled?.title ?? ''" :session="panelled?.session ?? ''" :chat="thread.chat.value" :error="!!thread.error.value" :now="now" :persona="thread.persona.value ?? null">
      <template v-if="pile.place.value" #nav>
        <HomeThreadPile :place="pile.place.value" :title="panelled?.title ?? ''" :keys="pileKeys" @step="pile.step" />
      </template>
      <template v-if="pile.end.value" #default>
        <HomeThreadPileEnd :left="pile.left.value" :tally="pile.tally.value" @back="pile.step(-1)" @home="pile.open.value = false" />
      </template>
      <template v-if="panelled && home.canClose(panelled)" #actions>
        <HomeThreadClose :busy="home.answering.value" @close="closePanel" />
      </template>
      <template v-if="panelled && home.canReply(panelled) && panelled.door" #footer>
        <BaseComposer :key="panelled.key" v-model="pile.draft.value" surface="reply" :busy="home.answering.value" :label="t('shell.home.threads.reply.send')" :placeholder="t('shell.home.threads.reply.placeholder', { agent: panelled.agent })" data-test="panel-reply" @submit="tellPanel" />
      </template>
    </SessionThread>
    <AppPalette v-model:open="palette" v-model:search-term="typed" :commands="bound" :cards="found" :answered="answered" @run="run" @open="(n) => navigateTo(`/cards/${n}`)" />
    <AppCurtainHub v-model:open="hubOpen" :hub="hub" :kept="kept" :here="crumbs.length > 1 ? crumbs.at(-1)!.label : null" />
    <Transition name="curtain"><AppCurtain v-if="reach.state.value !== 'up'" :state="reach.state.value" :kept="kept" @retry="reach.retry" /></Transition>
    <ClientOnly><component :is="overlay" v-for="(overlay, i) in overlays" :key="i" /></ClientOnly>
  </div>
</template>
