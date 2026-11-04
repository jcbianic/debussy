<script setup lang="ts">
import type { ExtensionsView, SidebarLinkView, SidebarView } from "../../contract-guildery/extensions";
import { providesFeature } from "~/utils/features";
import { featuredOf, needsHuman } from "~/utils/home";
import { isRunning, releasePipeline } from "~/utils/releases";
const { openNewTask } = useOverlays();
const cardId = useCardRoute();
const { gw, cards, contexts, context: ctxFilter, card, pipeline, waitingSelf, waitingYou, runningSessions, vThreads, mailLive, drift } = useConsole();
const name = computed(() => brandNameOf(gw.snapshot.value));
const NuxtLinkC = resolveComponent("NuxtLink");
const { collapsed: wide, toggle } = useSidebar();
const nav = useNav();
// Déconnexion en POST (un site tiers ne peut pas déconnecter) : fetch porte l'Origin, un formulaire sous Referrer-Policy no-referrer porterait `null`.
async function logout() { try { await fetch("/logout", { method: "POST", redirect: "manual" }); } finally { location.assign("/"); } }
// En tiroir (largeur étroite), la barre est toujours dépliée.
const collapsed = computed(() => wide.value && !nav.narrow.value);
const route = useRoute();
defineShortcuts({ meta_b: toggle });

const running = runningSessions;
const releasesNav = useReleases();
// La liste, puis le détail de chaque release en cours : ses cartes font la mini-ligne sous Releases. L'un après l'autre :
// loadDetail écrit `details` d'un bloc ({ ...details, [id] } lu avant sa requête), deux lectures simultanées s'écraseraient.
usePoll(async () => {
  await releasesNav.refresh();
  for (const r of releasesNav.releases.value.filter(isRunning)) await releasesNav.loadDetail(r.id);
}, 30_000);
// Le courrier relu en fond : il nourrit le badge de Conversations (les fils qui attendent ta réponse), sur toutes les pages.
const mailNav = useMail();
usePoll(mailNav.refresh, 30_000);
// Les conversations qui attendent ta réponse (l'agent a répondu en dernier) : la v1 ne tient pas de non-lus par fil.
const waitingReply = computed(() => vThreads.value.filter((t) => t.state === "waiting-you").length);

// Les releases en cours, sous le lien Releases : repliées par défaut (état retenu par navigateur), dépliées d'office sur une page /releases/<id>.
const relOpen = usePref<boolean>("debussy-sidebar-releases", false);
const relHereId = computed(() => { const m = /^\/releases\/([^/]+)/.exec(route.path); return m ? decodeURIComponent(m[1]!) : null; });
const relForced = ref(false);
watch(relHereId, (id) => { relForced.value = !!id; }, { immediate: true });
const relShown = computed(() => relOpen.value || relForced.value);
const relToggle = () => { const open = !relShown.value; relOpen.value = open; relForced.value = false; };
const relRunning = computed(() => releasesNav.releases.value.filter(isRunning)
  .map((r) => ({ id: r.id, title: r.title, version: releasesNav.versions.value[r.id] ?? r.version ?? r.id, waiting: releasesNav.waiting(r).length }))
  .sort((a, b) => a.version.localeCompare(b.version, undefined, { numeric: true })));

// Le flux : les releases (la production de la Guildery), l'auto-amélioration (l'usine qui s'améliore), les conversations.
// Le board de production (/board/production) n'y est que par la section de l'instance (plus bas), qui prend alors la place de Releases. La page Décisions (/courrier) est débranchée (proposition
// 2026-11-03-d7) : on parle au maestro dans Conversations ; une ask n'y est pas lisible sans son fil, son nombre ne fait donc pas badge ici.
const flow = computed(() => [
  ...(releasesNav.available.value && !section.value ? [{ label: L.releases.nav, sub: L.releases.navSub, icon: "i-lucide-rocket", to: "/releases", soon: false, flow: releasePipeline(releasesNav.releases.value), badge: releasesNav.totalWaiting.value, tone: "human", hint: L.sidebar.toDecideOrAnswer(releasesNav.totalWaiting.value), fold: true }] : []),
  { label: L.boards.self, sub: L.brand.self(name.value), icon: "i-lucide-infinity", to: "/board/self", flow: pipeline("self"), badge: waitingSelf.value, tone: "human", hint: L.sidebar.toDecideOrAnswer(waitingSelf.value) },
  { label: L.sidebar.conversations, sub: "", icon: "i-lucide-messages-square", to: "/conversations", soon: !gw.has("conversations") && !mailLive.value, badge: waitingReply.value, tone: "human", hint: L.sidebar.waitingReply(waitingReply.value) },
]);
const cur = computed(() => (cardId.value ? card(cardId.value) : undefined));
const curBoard = computed(() => (cur.value ? (cur.value.context === "self" ? "/board/self" : "/board/production") : null));
// Sur une carte : le prochain à trancher exclut la carte affichée.
const nextShown = computed(() => featuredOf(cards.value, ctxFilter.value, cardId.value ?? undefined));
const router = useRouter();
const scrollTop = async (to: string) => { if (route.path !== to) await router.push(to); window.scrollTo({ top: 0, behavior: "smooth" }); nav.open.value = false; };
// « À toi » : ce que le contexte actif attend de l'humain, le même nombre que sur l'Accueil (les badges des boards gardent leur périmètre).
const waitingTotal = waitingYou;
const on = (to: string) => route.path === to || route.path.startsWith(to + "/");
const inControl = computed(() => on("/control") || on("/sessions"));
const inSettings = computed(() => on("/instance"));

// La section que déclare l'instance (son operating/sidebar.json, MAPPING.md § 27) : titre, icône, liens. Lue une fois quand le cœur
// l'annonce (`features` : sidebar), elle prend la place de « Releases » ; sans elle (pas de fichier, fichier invalide), la barre d'avant.
const section = useState<SidebarView | null>("sidebar-section", () => null);
watch(() => providesFeature(gw.snapshot.value, "sidebar"), async (served) => {
  if (!served) { section.value = null; return; }
  if (!import.meta.client) return;
  try { section.value = (await gw.get<ExtensionsView>("/api/extensions")).sidebar ?? null; } catch { section.value = null; }
}, { immediate: true });
// Dépliée par défaut, état retenu par navigateur ; dépliée d'office sur la page d'un de ses liens.
const secOpen = usePref<boolean>("debussy-sidebar-section", true);
// Un lien de contexte est « ici » sur le board de production filtré par ce contexte ; un lien de page, sur sa page.
const secHere = (l: SidebarLinkView) => (l.context ? route.path === "/board/production" && ctxFilter.value === l.context : on(l.to.split("?")[0]!));
const secIn = computed(() => section.value?.links.some(secHere) ?? false);
const secForced = ref(false);
watch(secIn, (v) => { secForced.value = v; }, { immediate: true });
const secShown = computed(() => secOpen.value || secForced.value);
const secToggle = () => { const open = !secShown.value; secOpen.value = open; secForced.value = false; };
const secDot = (id: string) => contexts.value.find((c) => c.id === id)?.color ?? "var(--sk-rail-ink2)";
// Le badge d'un lien de contexte : ses cartes qui attendent l'humain, comme ceux des boards.
const secWaiting = (id: string) => cards.value.filter((c) => c.context === id && needsHuman(c)).length;
</script>

<template>
  <aside id="rail" class="rail" :data-collapsed="collapsed || undefined" :data-drawer="nav.open.value || undefined" :role="nav.narrow.value ? 'dialog' : undefined" :aria-modal="nav.narrow.value && nav.open.value ? 'true' : undefined" :aria-label="L.sidebar.nav">
    <div class="brand">
      <NuxtLink to="/" class="id" :aria-label="`${name}, accueil`">
        <span class="logo"><img :src="brandIconOf(gw.snapshot.value)" alt="" width="40" height="40"></span>
        <span v-if="!collapsed" class="who"><b>{{ name }}</b><small>{{ L.brand.poweredBy }}</small></span>
      </NuxtLink>
      <button v-if="nav.narrow.value" type="button" class="fold" :aria-label="L.sidebar.close" @click="nav.open.value = false"><UIcon name="i-lucide-x" class="size-[18px]" /></button>
      <UTooltip v-else :text="collapsed ? L.sidebar.expand : L.sidebar.collapse" :content="{ side: 'right' }" :kbds="['meta', 'B']">
        <button type="button" class="fold" :aria-label="collapsed ? L.sidebar.expand : L.sidebar.collapse" :aria-expanded="!collapsed" @click="toggle">
          <UIcon :name="collapsed ? 'i-lucide-panel-left-open' : 'i-lucide-panel-left-close'" class="size-[18px]" />
        </button>
      </UTooltip>
    </div>

    <UTooltip v-if="gw.has('contexts')" :text="L.sidebar.context" :kbds="['C', '0-3']" :content="{ side: 'right' }" :disabled="!collapsed"><div class="ctxwrap"><ContextSwitcher :collapsed="collapsed" /></div></UTooltip>

    <nav class="group" :aria-label="L.sidebar.home">
      <UTooltip :text="L.sidebar.home" :content="{ side: 'right' }" :disabled="!collapsed">
        <NuxtLink to="/" class="link" :aria-current="route.path === '/' ? 'page' : undefined">
          <UIcon name="i-lucide-house" class="size-[18px] ico" />
          <span v-if="!collapsed" class="txt"><b>{{ L.sidebar.home }}</b></span>
        </NuxtLink>
      </UTooltip>
    </nav>

    <nav class="group" :aria-label="L.sidebar.flow">
      <p v-if="!collapsed" class="cap"><span>{{ L.sidebar.flow }}</span><span v-if="waitingTotal" class="tot num">{{ L.sidebar.toYou(waitingTotal) }}</span></p>
      <UTooltip v-if="cardId && !nextShown" :text="L.sidebar.noneToDecide" :content="{ side: 'right' }" :disabled="!collapsed">
        <span class="link calm none"><UIcon name="i-lucide-gavel" class="size-[18px] ico" /><span v-if="!collapsed" class="txt"><b>{{ L.sidebar.nextToDecide }}</b><small>{{ L.sidebar.noneToDecide }}</small></span></span>
      </UTooltip>
      <UTooltip v-else-if="cardId && nextShown" :text="L.sidebar.nextToDecideTitle(nextShown.title)" :content="{ side: 'right' }" :disabled="!collapsed">
        <NuxtLink :to="`/board/tasks/${nextShown.task}`" class="link calm">
          <UIcon name="i-lucide-gavel" class="size-[18px] ico" />
          <span v-if="!collapsed" class="txt"><b>{{ L.sidebar.nextToDecide }}</b><small class="tr">{{ nextShown.title }}</small></span>
          <span v-if="waitingTotal" class="badge" data-tone="human"><span aria-hidden="true">{{ waitingTotal }}</span><span class="sr-only">{{ L.sidebar.toYou(waitingTotal) }}</span></span>
        </NuxtLink>
      </UTooltip>
      <UTooltip v-else-if="nextShown" :text="L.sidebar.nextToDecideTitle(nextShown.title)" :content="{ side: 'right' }" :disabled="!collapsed">
        <NuxtLink :to="`/board/tasks/${nextShown.task}`" class="next"><UIcon name="i-lucide-gavel" class="size-4" /><span v-if="!collapsed">{{ L.sidebar.nextToDecide }}</span><UIcon v-if="!collapsed" name="i-lucide-arrow-right" class="size-4 ml-auto" /></NuxtLink>
      </UTooltip>
      <template v-if="section">
      <div class="row">
      <UTooltip :text="section.title" :content="{ side: 'right' }" :disabled="!collapsed">
        <NuxtLink v-if="collapsed" :to="section.links[0]!.to" class="link" :aria-current="secIn ? 'page' : undefined" :aria-label="section.title">
          <UIcon :name="section.icon" class="size-[18px] ico" />
        </NuxtLink>
        <button v-else type="button" class="link sec" :aria-expanded="secShown" aria-controls="rail-section" @click="secToggle">
          <UIcon :name="section.icon" class="size-[18px] ico" />
          <span class="txt"><b>{{ section.title }}</b></span>
          <UIcon name="i-lucide-chevron-down" class="size-4 chev" :data-open="secShown || undefined" />
        </button>
      </UTooltip>
      </div>
      <ul v-if="secShown && !collapsed" id="rail-section" class="kids">
        <li v-for="l in section.links" :key="l.to">
          <NuxtLink :to="l.to" class="child" :aria-current="secHere(l) ? 'page' : undefined">
            <i v-if="l.context" class="dot" :style="{ background: secDot(l.context) }" aria-hidden="true" /><span class="tt">{{ l.label }}</span>
            <span v-if="l.context && secWaiting(l.context)" class="badge" data-tone="human"><span aria-hidden="true">{{ secWaiting(l.context) }}</span><span class="sr-only">{{ L.sidebar.toDecideOrAnswer(secWaiting(l.context)) }}</span></span>
          </NuxtLink>
        </li>
      </ul>
      </template>
      <template v-for="l in flow" :key="l.to">
      <div class="row">
      <UTooltip :text="`${l.label} · ${l.hint}`" :content="{ side: 'right' }" :disabled="!collapsed">
        <component :is="l.soon ? 'span' : NuxtLinkC" :to="l.soon ? undefined : l.to" class="link" :aria-disabled="l.soon || undefined" :class="{ soon: l.soon, here: !l.soon && curBoard === l.to }" :aria-current="!l.soon ? (curBoard === l.to ? 'location' : on(l.to) ? 'page' : undefined) : undefined">
          <UIcon :name="l.icon" class="size-[18px] ico" />
          <span v-if="!collapsed" class="txt"><b>{{ l.label }}</b><small v-if="l.sub">{{ l.sub }}</small><span v-if="l.flow" class="pipe" role="img" :aria-label="`${L.sidebar.steps} : ${l.flow.map((f) => `${f.label} ${f.n}`).join(', ')}`"><i v-for="f in l.flow" :key="f.id" :data-step="f.id" :style="{ flex: f.n || 0 }" :title="`${f.label} : ${f.n}`" /></span></span>
          <span v-if="l.soon && !collapsed" class="later">{{ L.sidebar.soon }}</span>
          <span v-else-if="l.badge" class="badge" :data-tone="l.tone"><span aria-hidden="true">{{ l.badge }}</span><span class="sr-only">{{ l.hint }}</span></span>
        </component>
      </UTooltip>
      <UTooltip v-if="l.fold && !collapsed" :text="relShown ? L.sidebar.hideReleases : L.sidebar.showReleases" :content="{ side: 'right' }">
        <button type="button" class="fold sub" :aria-label="relShown ? L.sidebar.hideReleases : L.sidebar.showReleases" :aria-expanded="relShown" aria-controls="rail-releases" @click="relToggle">
          <UIcon name="i-lucide-chevron-down" class="size-4 chev" :data-open="relShown || undefined" />
        </button>
      </UTooltip>
      </div>
      <ul v-if="l.fold && relShown && !collapsed" id="rail-releases" class="kids">
        <li v-for="r in relRunning" :key="r.id">
          <NuxtLink :to="`/releases/${encodeURIComponent(r.id)}`" class="child" :aria-current="relHereId === r.id ? 'page' : undefined">
            <code>{{ r.version }}</code><span class="sep" aria-hidden="true">·</span><span class="tt">{{ r.title }}</span>
            <span v-if="r.waiting" class="badge" data-tone="human"><span aria-hidden="true">{{ r.waiting }}</span><span class="sr-only">{{ L.sidebar.releaseToYou(r.version, r.waiting) }}</span></span>
          </NuxtLink>
        </li>
        <li v-if="!relRunning.length" class="child none">{{ L.sidebar.noRunningRelease }}</li>
      </ul>
      <NuxtLink v-if="cur && curBoard === l.to && !collapsed" :to="`/board/tasks/${cur.task}`" class="child" :aria-label="L.sidebar.openCard(cur.task, cur.title)" @click.prevent="scrollTop(`/board/tasks/${cur.task}`)">
        <ContextChip :context="cur.context" size="sm" /><code>{{ cur.task }}</code><span class="tt">{{ cur.title }}</span>
      </NuxtLink>
      </template>
    </nav>

    <div class="foot">
      <UTooltip v-if="cardId && gw.can('problem')" :text="L.sidebar.newTask" :kbds="['meta', 'J']" :content="{ side: 'right' }" :disabled="!collapsed">
        <button type="button" class="newbtn" :aria-label="L.sidebar.newTask" @click="openNewTask({ from: 'screen' })">
          <UIcon name="i-lucide-plus" class="size-[18px]" />
          <template v-if="!collapsed"><span class="nl">{{ L.sidebar.newTask }}</span><UKbd value="meta" /><UKbd value="J" /></template>
        </button>
      </UTooltip>
      <UTooltip :text="L.sidebar.controlTitle(running)" :content="{ side: 'right' }" :disabled="!collapsed">
        <NuxtLink to="/control" class="link slim" :aria-current="inControl ? 'page' : undefined">
          <UIcon name="i-lucide-radar" class="size-[18px] ico" />
          <span v-if="!collapsed" class="txt"><b>{{ L.sidebar.control }}</b><small v-if="gw.has('sessions')" class="run">{{ L.sidebar.sessionsRunning(running) }}</small></span>
        </NuxtLink>
      </UTooltip>
      <UTooltip :text="L.sidebar.settingsTitle" :content="{ side: 'right' }" :disabled="!collapsed">
        <NuxtLink to="/instance" class="link slim" :aria-current="inSettings ? 'page' : undefined">
          <UIcon name="i-lucide-settings" class="size-[18px] ico" />
          <span v-if="!collapsed" class="txt"><b>{{ L.sidebar.settings }}</b></span>
          <span v-if="drift" class="alert"><span class="sr-only">{{ L.sidebar.behind(drift) }}</span></span>
        </NuxtLink>
      </UTooltip>
      <UTooltip :text="L.sidebar.logout" :content="{ side: 'right' }" :disabled="!collapsed">
        <button type="button" class="link slim logout" @click="logout">
          <UIcon name="i-lucide-log-out" class="size-[18px] ico" />
          <span v-if="!collapsed" class="txt"><b>{{ L.sidebar.logout }}</b></span>
        </button>
      </UTooltip>
    </div>
  </aside>
</template>

<style scoped>
.rail { position: sticky; top: 0; height: 100dvh; display: flex; flex-direction: column; gap: 6px; padding: 14px 10px 10px; background: var(--sk-rail-bg); color: var(--sk-rail-ink); border-right: 1px solid var(--sk-rail-line); overflow-y: auto; overflow-x: hidden; }
.rail :focus-visible { outline-color: var(--sk-rail-ink); }
.brand { display: flex; align-items: center; justify-content: space-between; gap: 6px; padding: 0 0 8px; }
[data-collapsed] .brand { flex-direction: column; gap: 8px; }
.id { display: flex; align-items: center; gap: 11px; min-width: 0; color: var(--sk-rail-ink); text-decoration: none; }
.logo { flex: none; display: grid; place-items: center; width: 42px; height: 42px; border-radius: calc(var(--sk-radius) * 1.6); background: var(--sk-logo-tile); box-shadow: 0 0 0 1px rgb(255 255 255 / .1); }
.logo img { width: 34px; height: 34px; object-fit: contain; }
.who { display: flex; flex-direction: column; line-height: 1.15; min-width: 0; }
.who b { font: var(--sk-title-weight) 17px/1.1 var(--sk-font-display); letter-spacing: .14em; text-transform: uppercase; }
.who small { margin-top: 3px; font: 11px var(--sk-font-mono); color: var(--sk-rail-ink2); letter-spacing: .04em; }
.fold { flex: none; display: grid; place-items: center; width: 32px; height: 32px; border: 0; border-radius: var(--sk-radius); background: none; color: var(--sk-rail-ink2); cursor: pointer; }
.fold:hover { background: var(--sk-rail-on); color: var(--sk-rail-ink); }


.group { display: flex; flex-direction: column; gap: 1px; margin-top: 4px; }
.cap { font-size: 11px; display: flex; justify-content: space-between; align-items: baseline; gap: 8px; margin: 4px 10px 5px; font: 600 10.5px/1 var(--sk-font-mono); letter-spacing: .1em; text-transform: uppercase; color: var(--sk-rail-ink2); }
.link { display: flex; align-items: center; gap: 11px; padding: 8px 10px; border-radius: var(--sk-radius); color: var(--sk-rail-ink2); text-decoration: none; position: relative; }
[data-collapsed] .link { justify-content: center; padding: 9px 0; }
.link:hover { background: var(--sk-rail-on); color: var(--sk-rail-ink); }
.link[aria-current] { background: var(--sk-rail-on); color: var(--sk-rail-ink); }
.txt { display: flex; flex-direction: column; line-height: 1.2; min-width: 0; }
.txt b { font-weight: 500; font-size: 14px; } .link[aria-current] .txt b { font-weight: 600; }
.txt small { font-size: 12px; }
.run { color: var(--sk-ink3); }
.slim { padding: 7px 10px; min-height: 32px; } .slim .txt b { font-size: 13px; font-weight: 400; }
.badge { margin-left: auto; min-width: 20px; padding: 1px 6px; text-align: center; border-radius: 99px; font: 600 11px/18px var(--sk-font-mono); background: var(--sk-rail-ink); color: var(--sk-rail-bg); }
[data-collapsed] .badge { position: absolute; top: 2px; right: 6px; margin: 0; min-width: 16px; padding: 0 4px; font-size: 10px; line-height: 16px; }
.badge[data-tone="human"] { background: var(--sk-human); color: var(--sk-human-on); }
.badge[data-tone="info"] { background: transparent; color: var(--sk-rail-ink); box-shadow: inset 0 0 0 1.5px var(--sk-rail-ink2); }
.tot { font: 600 10.5px var(--sk-font-mono); letter-spacing: .02em; text-transform: none; color: var(--sk-rail-warn); }
.next { display: flex; align-items: center; gap: 9px; margin: 0 0 4px; padding: 7px 10px; border: 1px solid var(--sk-rail-warn); border-radius: var(--sk-radius); background: color-mix(in oklab, var(--sk-rail-warn) 14%, transparent); color: var(--sk-rail-ink); font-size: 13px; font-weight: 600; text-decoration: none; }
.next:hover { background: color-mix(in oklab, var(--sk-rail-warn) 26%, transparent); }
[data-collapsed] .next { justify-content: center; padding: 8px 0; }
.alert { margin-left: auto; width: 8px; height: 8px; border-radius: 99px; background: var(--sk-rail-warn); }
[data-collapsed] .alert { position: absolute; top: 5px; right: 12px; margin: 0; }

.foot { margin-top: auto; display: flex; flex-direction: column; gap: 1px; padding-top: 8px; border-top: 1px solid var(--sk-rail-line); }
.cards { display: flex; flex-direction: column; gap: 6px; margin-top: 6px; }
[data-collapsed] .cards { gap: 2px; }
.link.here { background: var(--sk-rail-on); color: var(--sk-rail-ink); } .link.here .txt b { font-weight: 700; }
.child { display: flex; align-items: center; gap: 7px; margin: 1px 0 3px 18px; padding: 5px 8px; border-left: 2px solid var(--sk-rail-line); border-radius: 0 var(--sk-radius) var(--sk-radius) 0; color: var(--sk-rail-ink); text-decoration: none; font-size: 12px; min-width: 0; }
.child:hover { background: var(--sk-rail-on); }
.child code { font: 600 11px var(--sk-font-mono); color: var(--sk-rail-ink2); flex: none; }
.child .tt { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.row { display: flex; align-items: center; gap: 2px; } .row > .link { flex: 1; min-width: 0; }
.fold.sub { width: 28px; height: 28px; } .chev { transition: transform .15s; transform: rotate(-90deg); } .chev[data-open] { transform: none; }
.kids { list-style: none; margin: 0; padding: 0; }
.kids .child { color: var(--sk-rail-ink2); } .kids .child[aria-current] { background: var(--sk-rail-on); color: var(--sk-rail-ink); font-weight: 600; }
.kids .sep { color: var(--sk-rail-ink2); flex: none; } .kids .badge { flex: none; }
.sec { background: none; border: 0; width: 100%; font: inherit; text-align: left; cursor: pointer; } .sec .chev { margin-left: auto; flex: none; }
.kids .dot { flex: none; width: 8px; height: 8px; border-radius: 99px; }
.child.none { cursor: default; opacity: .8; } .child.none:hover { background: none; }
.calm { font-size: 13px; } .calm.none { cursor: default; opacity: .8; } .calm.none:hover { background: none; color: var(--sk-rail-ink2); }
.tr { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.newbtn { display: flex; align-items: center; gap: 10px; width: 100%; margin-bottom: 4px; padding: 8px 10px; min-height: 36px; border: 1px solid var(--sk-rail-line); border-radius: var(--sk-radius); background: var(--sk-rail-on); color: var(--sk-rail-ink); font: 500 13px var(--sk-font-body, inherit); cursor: pointer; }
.newbtn:hover { border-color: var(--sk-rail-ink2); } .newbtn .nl { flex: 1; text-align: left; }
[data-collapsed] .newbtn { justify-content: center; padding: 9px 0; }
.logout { background: none; border: 0; width: 100%; font: inherit; color: inherit; text-align: left; cursor: pointer; }
</style>

<style scoped>
.ctxwrap { margin-bottom: 2px; }
.link.soon { opacity: .62; cursor: default; } .link.soon:hover { background: none; color: var(--sk-rail-ink2); }
.later { margin-left: auto; font: 600 10.5px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-rail-ink2); }
/* Mini-pipeline : l'état du flux d'un coup d'œil. Largeur de segment = nombre de cartes ; ambre = attend l'humain. */
.pipe { display: flex; gap: 2px; width: 100%; height: 5px; margin-top: 7px; }
.pipe i { min-width: 0; border-radius: 99px; background: var(--seg, var(--sk-rail-ink2)); }
.pipe i:not([style*="flex: 0"]) { min-width: 6px; }
.pipe i[style*="flex: 0"] { flex: 0 0 4px !important; opacity: .28; }
.pipe i[data-step="framing"] { --seg: var(--sk-rail-ink2); }
.pipe i[data-step="awaiting-verdict"] { --seg: var(--sk-rail-warn); }
.pipe i[data-step="building"] { --seg: var(--sk-rail-info); }
.pipe i[data-step="review"] { --seg: var(--sk-rail-ink); }
.pipe i[data-step="landing"] { --seg: var(--sk-rail-ok); }
</style>
