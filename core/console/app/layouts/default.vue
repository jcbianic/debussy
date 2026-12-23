<script setup lang="ts">
import type { Component } from "vue";
import type { HomeReads } from "~/utils/home";
import { libraryFilterOf } from "~/utils/libraryFilter";
import { demandAgents, type DemandAgent } from "~/utils/demand";

const { t } = useI18n();
const { director: who } = useDirectorSpeaker();
const { extensionNav } = useAppConfig();
const boardsNav = useBoardNav();
const planNav = usePlanNav();
const drawn = ref(false);   // the upkeep is read in the browser, or put in the payload by a page the layout is drawn before: the sidebar names who holds the instance's post once mounted, onto its role that the server drew
onMounted(() => { drawn.value = true; });
const operationNav = [useAgentNav(), useLibraryNav(), useObservabilityNav()];
const sections = computed<NavSection[]>(() => [
  { id: "home", items: [homeEntry(hand.value, tongue.value), ...extensionEntries(extensionNav, about.value?.extensions, tongue.value), planNav.value] },
  { id: "boards", label: t("shell.sidebar.boards"), items: boardsNav.value.items },
  { id: "operation", label: t("shell.sidebar.operation"), items: [...operationNav.map((b) => b.value), { ...INSTANCE_STEWARD_NAV, label: stewardNamed(drawn.value ? steward.agent.value : null, tongue.value) }] },
]);

provide(MENTIONS, useMentions());
provide(REWORD, useReword());
const resumeBoard = useBoardResume();
const { copy } = useNotify();
const instanceLink = useInstanceNav();
const extensionsNav = computed(() => extensionsAlert({ ...EXTENSIONS_NAV, label: t("instance.extensions") }, about.value?.extensions ?? [], tongue.value));
const shortcutsPage = computed(() => ({ ...SHORTCUTS_PAGE, label: t("instance.shortcutsTitle") }));
const accountPage = computed(() => ({ ...ACCOUNT_PAGE, label: t("account.title") }));
const route = useRoute();
const crumbNames = useCrumbNames();
const said = useCrumbTrail();
const cardShown = useCardTrail(() => (String(route.name ?? "").startsWith("cards-id") ? String(route.params.id) : ""));
const trail = computed(() => (said.value?.path === route.path ? said.value : cardShown.value));
const homeCrumbs = useSessionHomeCrumbs(() => (route.name === "observability-sessions-key" ? String(route.params.key) : ""));
const tongue = useTongue();
const speaker = computed(() => directorVoice(who.value, tongue.value));
const { to: arriving, late: arrivingLate } = useArrival();
const place = computed(() => arriving.value ?? route);   // where the Director is going, as soon as he clicked: the sidebar and the crumbs answer before the page
const here = computed(() => navPath(place.value.path, trail.value));
const crumbs = computed<Crumb[]>((before) => keepSame(before, shapeCrumbs(trail.value?.path === place.value.path ? trail.value.crumbs : (!arriving.value && homeCrumbs.value) || resolveCrumbs(place.value.meta.crumbs, place.value.params, crumbNames.value, tongue.value), tongue.value)));

const { palette: colours, palettes, style, styles, curtain, curtains, loadPulled } = useAppearance();   // not `palette`: that is the commands' (⌘K)
const { mode, modes } = useMode();
const reducedMotion = useReducedMotion();
const { language, languages } = useLanguage();
const drawer = useNavDrawer();
useWindowWidth();
const aside = useAsideDrawer();
const { folded: collapsed, toggle } = useSidebar(() => route.meta.wide === true);
const onHome = () => route.path === "/";
const onObservability = () => route.path.startsWith("/observability");
// The Library's eight lists are read here, once on each arrival on one of its views (the route's meta, never its path or its query), so that a tab's click reads nothing; each layer reads its own, the tabs wear their counts, and a page that acted tells `changed`.
const onLibrary = () => !!route.meta.library;
const libraryTerm = () => libraryFilterOf(route.query).q;
const agentLibrary = useAgentLibrary(onLibrary, libraryTerm);
const libraryReads = [agentLibrary, useBoardLibraryTally(onLibrary, libraryTerm), useInstanceSkinsTally(onLibrary, libraryTerm)];
provideLibraryBar({ said: agentLibrary.said, tallies: Object.assign({}, ...libraryReads.map((r) => r.tallies)), sources: () => agentLibrary.sources.value?.map((s) => s.source), changed: () => Promise.all(libraryReads.map((r) => r.refresh())) });   // the sources plugged, as the selector of the bar and the address's `?source=` know them
// One rule for the tabs of Observabilité: what asks for attention, or no badge (`useObservabilityCounts`). The cards' is the rail's own count, those that wait for the Director; the missions have none.
const awaitingOff = useBoardAwaiting();
provideObservabilityCounts({
  ...browserReads(() => ({ [tk("session.title")]: useSessionRunning(), [tk("queue.title")]: useQueueWaiting(onObservability) }), onObservability()),
  [tk("card.title")]: () => (awaitingOff.value ? { count: awaitingOff.value, title: t("shell.observability.blocked", { n: awaitingOff.value }) } : undefined),
});
provideOwners({ card: cardOwner, board: boardOwner });
// The header's tools are read in the browser, once the page is drawn, and drawn there under one `<ClientOnly>`: a key a page reads at the server (the upkeep on the Instance page) would else reach the browser in the payload, which would hydrate the header onto other data (card 596, ADR 0104 D1). The Home reads them too, for its health and its notices: it is drawn without them, their place kept.
const { host, hostError, capacity, capacityError, ceilings, steward, providers, vibeQuota, quotaQueued, quota, quotaRead, reloadQuota, pace, relaunch, relaunching, tried, refusedAt, dismiss, restartInstance, restartFailure } = browserReads(() => {
  const { host, error: hostError } = useHost();
  const { capacity, error: capacityError } = useSessionCapacity();
  const ceilings = useSessionCeilings();
  const steward = useInstanceSteward();
  const quotaQueued = computed(() => steward.upkeep.value?.attention.find((a) => a.kind === "quota")?.count ?? 0);
  const { providers } = useAccountProviders();
  const vibeQuota = useAccountQuota({ harness: "vibe" }).quota;
  const { quota, read: quotaRead, reload: reloadQuota, pace, relaunch, measuring: relaunching, tried, refusedAt, dismiss } = useAccountQuota({ look: true, queued: quotaQueued });
  const { restart: restartInstance, restartFailure } = useInstanceUpkeep();
  return { host, hostError, capacity, capacityError, ceilings, steward, providers, vibeQuota, quotaQueued, quota, quotaRead, reloadQuota, pace, relaunch, relaunching, tried, refusedAt, dismiss, restartInstance, restartFailure };
});
provide(QUOTA_RESET, computed(() => quota.value?.closed?.until ?? ""));
const { account, reload: readAccount, logout, leaving, logoutFailure } = useAccount({ immediate: false });
const leave = () => logout().then(() => reloadQuota());
// The header's pill, on every page: which Debussy runs and whether it lags (the gateway checks on its own), its check and its update;
// and whom the console runs for: the brand, the tab's title and its favicon are the instance's (Debussy's when it runs bare).
const { about, update, check, checking, failure, apply, applying, applyFailure } = useInstance();
const now = useNow();
const clock = () => now.value;   // the header's clock, a getter that does not change: the layout is not drawn again every second
const instanceDraft = browserReads(() => useInstanceDraft(() => about.value?.instance?.id ?? ""));
const { awaiting, stats, conversations } = browserReads(() => ({
  awaiting: useCardsAwaiting(onHome),
  stats: useCardStats(onHome),
  conversations: useInstanceConversations(onHome),   // the Home's threads: the instance's conversations, one call; read on every page since the rail and the tab's title count those at the Director's hand (a read of the ledger alone, on `/changes`); the server reads it on the Home alone
}), onHome());
if (import.meta.server && onHome()) useInstanceSetup();   // the page's own read, begun with the shell's: the server draws a page once its layout has read
const hand = computed(() => (onHome() && !home.loading.value ? home.hand.value : homeHandOff(awaitingOff.value, conversations.conversations.value, now.value)));
const { boards, ready: boardsRead } = useBoardList();
provideEvolution(boards);
const threadBoards = computed(() => homeThreadBoards(boards.value).map((b) => b.id));
if (onHome()) await boardsRead;   // the next read is of the boards this one names: a server follows no key that changes
const cardThreads = browserReads(() => useCardsOfBoards(() => threadBoards.value, onHome), onHome());
const resumeOnHome = async (id: string) => { await resumeBoard(`board-${id}`); await stats.refresh(); };
const refreshThreads = () => Promise.all([conversations.refresh(), cardThreads.refresh(), awaiting.refresh()]);
const { agents: agentApi } = useAssignmentsApi();
const demandOptions = shallowRef<DemandAgent[]>([]);
const demand = useHomeDemand({ boards, instance: computed(() => !!about.value?.instance), agents: demandOptions, refresh: refreshThreads });
const openDemand = async () => {
  if (!demandOptions.value.length) demandOptions.value = await agentApi().then((l) => demandAgents(l.agents, tongue.value)).catch(() => []);
  demand.show();
};
const homeReads: HomeReads = {
  cards: computed(() => awaiting.data.value?.cards), cardsError: awaiting.error, answered: computed(() => awaiting.data.value?.answered), refresh: awaiting.refresh,
  lines: stats.lines, linesError: stats.error, resumeBoard: resumeOnHome, boards,
  conversations: conversations.conversations, direct: conversations.direct, conversationsError: conversations.error, cardThreads: computed(() => cardThreads.data.value ?? undefined),
  refreshThreads, openDemand, fresh: demand.fresh,
  setup: resolveComponent("InstanceSetupRegion") as Component, conversation: resolveComponent("SessionConversationRegion") as Component,
  upkeep: computed(() => steward.upkeep.value ?? (steward.error.value ? null : undefined)), capacity, capacityError, host, hostError, quota: computed(() => quota.value ?? (quotaRead.value ? null : undefined)), relaunch: () => { relaunch(quotaQueued.value); }, relaunching, refusedAt,
};
provideHome(homeReads);
const home = useHome(homeReads);
const stamp = useInstanceIconStamp();
const brand = computed(() => instanceBrand(about.value, stamp.value));
const favicon = computed(() => instanceFaviconUrl(about.value?.instance, stamp.value));
useHead(() => {   // a getter: what the title says of the hand (read here, so that the head is made again when it moves) is tracked
  const [named, waiting] = [about.value, hand.value];
  return { titleTemplate: (title) => instanceTitle(title, named, waiting), link: [{ key: "icon", rel: "icon", type: "image/svg+xml", href: favicon.value }] };
});

const palette = usePalette();
const typed = ref("");
const { cards: found, answered } = useCardSearch(typed);
watch(palette, (shown) => { if (!shown) typed.value = ""; });
const overlays = useOverlays();
const evolution = useEvolutionDialog(() => "instance");
const hubOpen = useHubOpen();
// The path, never the full path: a page that rewrites its query on arrival would close the lake the door has just opened.
watch(() => route.path, () => (hubOpen.value = false));
const fab = useBoardFab();   // the floating button that puts a card on any board (the command `newCard` opens it)
const { shortcuts } = browserReads(() => useInstanceShortcuts({ follow: true }));   // the keys are drawn in tooltips and `aria-keyshortcuts` alone: the defaults until they are read
const observabilityTabs = useObservabilityTabs();
const observability = computed(() => observabilityTabs.value.map((tab) => ({ ...tab, label: t("shell.observabilityTab", { tab: tab.label }), icon: OBSERVABILITY_NAV.icon })));
const parent = computed(() => parentPath(crumbs.value));
const { bound, catalogue, run } = useKeymap({
  destinations: () => [...navItems(sections.value), ...boardsNav.value.apart, ...observability.value, instanceLink.value, extensionsNav.value, shortcutsPage.value, accountPage.value],
  acts: (page) => ({
    palette: () => (palette.value = !palette.value),
    newCard: fab.targets.value.length ? () => (fab.open.value = true) : undefined,
    "draft.publish": instanceDraft.command.value,
    "evolution.ask": evolution.available.value ? () => (evolution.open.value = true) : undefined,
    hub: () => (hubOpen.value = !hubOpen.value),
    search: focusSearch,
    up: parent.value ? () => void navigateTo(parent.value!) : undefined,
    sidebar: () => (drawer.narrow.value ? (drawer.open.value = !drawer.open.value) : toggle()),
    "thread.next": page["thread.next"],
    "thread.prev": page["thread.prev"],
    rail: aside.owner.value ? () => (aside.narrow.value ? (aside.open.value = !aside.open.value) : asideToggle(aside)) : undefined,
  }),
  chosen: () => shortcuts.value?.chosen,
});
provideKeyboard({ bound, catalogue });   // the pages read the keymap and the catalogue (useKeyboard)
// What the sidebar and the header draw of the keymap: an arrival moves it four times (the page left takes its commands back, the next one
// says its own), and says the same of the sidebar each time (`keepSame`): it draws again the entries whose place changes, not all of them.
const keyedSections = computed<typeof sections.value>((before) => keepSame(before, sections.value.map((s) => ({ ...s, items: navWithKeys(s.items, bound.value) }))));
const footLinks = computed<NavItem[]>((before) => keepSame(before, navWithKeys([instanceLink.value, extensionsNav.value], bound.value)));
const HUNG: Record<string, Landmark> = { home: "house", plan: "moon", library: "peaks", observability: "boat", organisation: "heron" };
const hub = computed(() => hubOf(keyedSections.value, footLinks.value, (item, section) => (section.id === "boards" ? "bank" : HUNG[item.id])));
const foldKeys = computed<string[]>((before) => keepSame(before, commandKbds(bound.value, "sidebar")));
const paletteKeys = computed<string[]>((before) => keepSame(before, commandKbds(bound.value, "palette")));
const { scene: curtainScene } = useInstanceCurtain();
const kept = useCurtain(() => ({ scene: curtainScene.value, name: about.value ? (about.value.instance?.name ?? null) : undefined, version: about.value?.debussy, language: language.value }));
const reach = useReachable();
if (import.meta.server) readAhead(route.meta.reads?.(route) ?? []);   // the page's, behind the layout's own: the gateway answers them while the layout waits, then draws
// What the first screen of the Home draws: the server waits for it, and so does the curtain of a cold start, which nothing half drawn follows. The rest (the health, the quota, the instance's notices) comes after, in its place.
if (onHome()) await Promise.all([awaiting.ready, stats.ready, conversations.ready, cardThreads.ready]);
await settledReads();
</script>

<template>
  <div class="shell" :data-collapsed="collapsed || undefined">
    <a href="#main" class="shell__skip">{{ t('shell.skip') }}</a>
    <AppSidebar :sections="keyedSections" :brand="brand" :path="here" :collapsed="collapsed" :narrow="drawer.narrow.value" :open="drawer.open.value"
                :fold-keys="foldKeys" @toggle="toggle" @close="drawer.open.value = false" @resume="resumeBoard">
      <template #foot>
        <AppRailLink :item="footLinks[0]!" :current="isCurrent(footLinks[0]!, here)" :collapsed="collapsed && !drawer.narrow.value" />
        <AppRailLink :item="footLinks[1]!" :current="isCurrent(footLinks[1]!, here)" :collapsed="collapsed && !drawer.narrow.value" />
        <AccountLink :current="here.startsWith('/account')" :collapsed="collapsed && !drawer.narrow.value" />
        <AppAppearance v-model:palette="colours" v-model:style="style" v-model:curtain="curtain" v-model:mode="mode" v-model:language="language" :curtains="curtains" :populated="hubOpen" :reduced="reducedMotion" :palettes="palettes" :styles="styles" :modes="modes" :languages="languages" :collapsed="collapsed && !drawer.narrow.value" @open="loadPulled" @toggle="hubOpen = !hubOpen" />
      </template>
    </AppSidebar>
    <div v-if="drawer.open.value" class="shell__scrim" aria-hidden="true" @click="drawer.open.value = false" />
    <div class="shell__col" :inert="drawer.open.value || undefined">
      <AppHeader :crumbs="crumbs" :narrow="drawer.narrow.value" :open="drawer.open.value" :aside="aside.owner.value !== 0 && aside.narrow.value" :aside-open="aside.open.value"
                 :palette-keys="paletteKeys" :director="speaker" @open="drawer.open.value = true" @aside="aside.open.value = true" @palette="palette = true">
        <template #tools><ClientOnly>
          <template #fallback><div class="topbar__late" /></template>
          <div class="topbar__late">
          <SessionCapacityPill :capacity="capacity ?? null" :ceilings="ceilings.ceilings.value ?? null" :busy="ceilings.busy.value" :error="ceilings.failure.value" @set="ceilings.set" @reset="ceilings.reset" />
          <HostCard :host="host ?? null" />
          <AccountQuotaCard :providers="providers ?? []" :quota="quota" :vibe="vibeQuota" :clock="clock" :account="account ?? null" :leaving="leaving" :failure="logoutFailure" :queued="quotaQueued" :relaunching="relaunching" :tried="tried" @open="readAccount()" @logout="leave" @pace="pace" @relaunch="relaunch(quotaQueued)" @settled="dismiss()" />
          <InstanceStewardPill v-model="steward.draft.value" v-model:files="steward.files.value" :sessions="steward.sessions.value" :persona="steward.persona.value" :agent="steward.agent.value" :busy="steward.starting.value"
                              :failure="steward.startFailure.value" :clock="clock" @start="steward.start" />
          <InstanceDraftPill v-model:open="instanceDraft.open.value" :draft="instanceDraft.draft.value ?? null" :state="instanceDraft.state.value" :force="instanceDraft.force.value" :publishing="instanceDraft.publishing.value" :failure="instanceDraft.failure.value || restartFailure"
                             @publish="instanceDraft.publish" @restart="restartInstance" />
          <InstanceRepositoryRegion />
          <InstanceUpdatePill :about="about ?? null" :update="update" :upkeep="steward.upkeep.value ?? null" :clock="clock" :checking="checking" :check-error="failure" :applying="applying"
                              :apply-error="applyFailure" @check="check" @apply="apply" @copy="copy" />
          </div>
        </ClientOnly></template>
      </AppHeader>
      <main id="main" class="shell__main" :aria-busy="arrivingLate || undefined"><slot /><AppArrival v-if="arrivingLate" :name="crumbs.at(-1)?.label ?? ''" /></main>
    </div>
    <BoardNewCardFab v-model:open="fab.open.value" v-model:board="fab.board.value" v-model:form="fab.form.value" :boards="fab.targets.value" :read="fab.read.value" :unread="fab.unread.value" :busy="fab.adding.busy.value"
                     :error="fab.adding.failure.value" @submit="fab.add" />
    <BaseAskEvolutionDialog v-model:open="evolution.open.value" v-model:message="evolution.message.value" v-model:files="evolution.files.value" from="instance" :from-name="displayName(about)" :target="evolution.target.value"
                            :busy="evolution.busy.value" :failure="evolution.failure.value" @asked="evolution.submit" />
    <HomeDemand v-model:open="demand.open.value" v-model:form="demand.form.value" :choices="demand.choices.value" :boards="demand.boards.value" :agents="demand.agents.value" :busy="demand.busy.value" :error="demand.failure.value" @submit="demand.submit" />
    <AppPalette v-model:open="palette" v-model:search-term="typed" :commands="bound" :cards="found" :answered="answered" @run="run" @open="(n) => navigateTo(`/cards/${n}`)" />
    <AppCurtainHub v-model:open="hubOpen" :hub="hub" :kept="kept" :resume="route.fullPath !== '/'" :here="crumbs.length > 1 ? crumbs.at(-1)!.label : null" />
    <Transition name="curtain"><AppCurtain v-if="reach.state.value !== 'up'" :state="reach.state.value" :kept="kept" @retry="reach.retry" /></Transition>
    <ClientOnly><component :is="overlay" v-for="(overlay, i) in overlays" :key="i" /></ClientOnly>
  </div>
</template>
