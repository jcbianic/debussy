<script setup lang="ts">
// The front's composition root: the only part of the shell that knows the bricks. It composes their navigation, resolves the crumbs the page declares
// (definePageMeta({ crumbs })), holds the shell's state (fold, drawer, skin and mode, rail's panel) and passes it as props. Adding a brick: its layer in
// layers/, and its navigation entry below when it has one (a card is seen in its board; the list of every card is a tab of Observabilité). Its pages draw themselves in AppPage. The Observabilité page (the shell's: a tab per brick that has something to watch) has its
// own; the instance (ADR 0015) and the account (ADR 0020) are links at the foot, the instance first, then the appearance.
const bricks: ComputedRef<NavItem | NavItem[]>[] = [useSessionNav(), useBoardNav(), useObservabilityNav()];
const nav = computed(() => bricks.flatMap((b) => b.value));   // a brick gives one entry, or several (a board defined, an entry)

const instanceLink = useInstanceNav();   // the instance's link, at the very bottom of the sidebar
const route = useRoute();
const crumbNames = useCrumbNames();   // what a page calls a value of its route (useCrumbName)
const crumbs = computed(() => resolveCrumbs(route.meta.crumbs, route.params, crumbNames.value));

const { skin, skins } = useSkin();
const { mode, modes } = useMode();
const { collapsed, toggle } = useSidebar();
const drawer = useNavDrawer();
const aside = useAsideDrawer();
const { host } = useHost();   // the header's card: the machine at a glance, its measures in a popover
const { quota, reload: reloadQuota } = useAccountQuota({ look: true });
const { account, reload: readAccount, logout, leaving, logoutFailure } = useAccount({ immediate: false });   // read when the quota's popover opens
const leave = () => logout().then(() => reloadQuota());   // the header's card: the account's quota, read again by the probe when it is stale
const talk = useBoardTalk();   // the header's cards: each board's master, whose conversation opens in a panel from any page
// The header's pill, on every page: which Debussy runs and whether it lags (the gateway checks on its own), its check and its update;
// and whom the console runs for: the brand, the tab's title and its favicon are the instance's (Debussy's when it runs bare).
const { about, update, check, checking, failure, apply, applying, applyFailure } = useInstance();
const now = useNow();
const tag = computed(() => instanceTag(about.value));   // a dev instance: on the brand, and before the tab's title
const stamp = useInstanceIconStamp();
const brand = computed(() => instanceBrand(about.value, stamp.value));
const favicon = computed(() => instanceFaviconUrl(about.value?.instance, stamp.value));
useHead({ titleTemplate: (title) => instanceTitle(title, about.value), link: [{ key: "icon", rel: "icon", type: "image/svg+xml", href: favicon }] });
</script>

<template>
  <div class="shell" :data-collapsed="collapsed || undefined">
    <a href="#main" class="shell__skip">Aller au contenu</a>
    <AppSidebar :items="nav" :brand="brand" :path="route.path" :collapsed="collapsed" :narrow="drawer.narrow.value" :open="drawer.open.value" :tag="tag"
                @toggle="toggle" @close="drawer.open.value = false">
      <template #foot>
        <AppRailLink :item="instanceLink" :path="route.path" :collapsed="collapsed && !drawer.narrow.value" />
        <AccountLink :current="route.path.startsWith('/account')" :collapsed="collapsed && !drawer.narrow.value" />
        <AppAppearance v-model:skin="skin" v-model:mode="mode" :skins="skins" :modes="modes" :collapsed="collapsed && !drawer.narrow.value" />
      </template>
    </AppSidebar>
    <div v-if="drawer.open.value" class="shell__scrim" aria-hidden="true" @click="drawer.open.value = false" />
    <div class="shell__col" :inert="drawer.open.value || undefined">
      <AppHeader :crumbs="crumbs" :narrow="drawer.narrow.value" :open="drawer.open.value" :aside="aside.owner.value !== 0 && aside.narrow.value" :aside-open="aside.open.value"
                 @open="drawer.open.value = true" @aside="aside.open.value = true">
        <template #tools>
          <BoardMasterCard v-for="c in talk.cards.value" :key="c.board.id" :board="c.board" :master="c.master" :label="c.label" @open="talk.talking.value = c.board.id" />
          <HostCard :host="host ?? null" />
          <AccountQuotaCard :quota="quota" :account="account ?? null" :leaving="leaving" :failure="logoutFailure" @open="readAccount()" @logout="leave" />
          <InstanceUpdatePill :about="about ?? null" :update="update" :now="now" :checking="checking" :check-error="failure" :applying="applying"
                              :apply-error="applyFailure" @check="check" @apply="apply" />
        </template>
      </AppHeader>
      <main id="main" class="shell__main"><slot /></main>
    </div>
    <BoardMaster v-model:open="talk.open.value" v-model:message="talk.message.value" :board="talk.board.value" :master="talk.master.value" :chat="talk.chat.value"
                 :now="now" :busy="talk.telling.busy.value" :failure="talk.telling.failure.value" @tell="talk.tell" />
  </div>
</template>
