// L'orchestrateur de la barre latérale : tout ce qu'elle lit (cœur, cartes, releases, courrier, route) et ce qu'elle fait en fond (relire les releases et le
// courrier, charger la section de l'instance, se déconnecter). Les règles d'affichage (lien « ici », releases en cours, badges de section) sont dans
// utils/sidebarView (pur, testé) ; components/AppSidebar.vue n'a plus qu'à poser ces valeurs dans son gabarit.
import type { ExtensionsView, SidebarLinkView, SidebarView } from "../../contract-guildery/extensions";
import { providesFeature } from "~/utils/features";
import { featuredOf } from "~/utils/home";
import { isRunning, releasePipeline } from "~/utils/releases";
import { pathIsOn, releaseIdOfPath, runningReleases, sectionLinkHere, sectionWaiting } from "~/utils/sidebarView";

export function useSidebarOrchestrator() {
  const { openNewTask } = useOverlays();
  const cardId = useCardRoute();
  const { gw, cards, contexts, context: ctxFilter, card, pipeline, waitingSelf, waitingYou, runningSessions, vThreads, mailLive } = useConsole();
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
  const relHereId = computed(() => releaseIdOfPath(route.path));
  const relForced = ref(false);
  watch(relHereId, (id) => { relForced.value = !!id; }, { immediate: true });
  const relShown = computed(() => relOpen.value || relForced.value);
  const relToggle = () => { const open = !relShown.value; relOpen.value = open; relForced.value = false; };
  const relRunning = computed(() => runningReleases(releasesNav.releases.value, releasesNav.versions.value, releasesNav.waiting));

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
  const on = (to: string) => pathIsOn(route.path, to);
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
  const secHere = (l: SidebarLinkView) => sectionLinkHere(l, route.path, ctxFilter.value);
  const secIn = computed(() => section.value?.links.some(secHere) ?? false);
  const secForced = ref(false);
  watch(secIn, (v) => { secForced.value = v; }, { immediate: true });
  const secShown = computed(() => secOpen.value || secForced.value);
  const secToggle = () => { const open = !secShown.value; secOpen.value = open; secForced.value = false; };
  const secDot = (id: string) => contexts.value.find((c) => c.id === id)?.color ?? "var(--sk-rail-ink2)";
  // Le badge d'un lien de contexte : ses cartes qui attendent l'humain, comme ceux des boards.
  const secWaiting = (id: string) => sectionWaiting(cards.value, id);

  return {
    openNewTask, cardId, gw, contexts, name, NuxtLinkC, toggle, nav, logout, collapsed, route, running, relHereId, relShown, relToggle, relRunning, flow, cur, curBoard,
    nextShown, scrollTop, waitingTotal, on, inControl, inSettings, section, secHere, secIn, secShown, secToggle, secDot, secWaiting,
  };
}
