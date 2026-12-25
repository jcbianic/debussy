import latin from "#build/latin-fonts.mjs";
import { railSqueezedIn } from "../utils/rail.ts";

const A_YEAR = 60 * 60 * 24 * 365;   // as usePref remembers

export const useSidebar = (wide: () => boolean = () => false) => {
  const collapsed = usePref<boolean>("debussy-sidebar-collapsed", false);
  const squeezed = useState("sidebar-squeezed", () => wide());
  const sidebar = { collapsed, squeezed };
  return { collapsed, squeezed, folded: computed(() => sidebarFolded(sidebar)), toggle: () => sidebarToggle(sidebar) };
};

export const sidebarFolded = (sidebar: { collapsed: { value: boolean }; squeezed: { value: boolean } }) => sidebar.collapsed.value || sidebar.squeezed.value;

export function sidebarToggle(sidebar: { collapsed: { value: boolean }; squeezed: { value: boolean } }) {
  if (sidebarFolded(sidebar)) { sidebar.collapsed.value = false; sidebar.squeezed.value = false; } else sidebar.collapsed.value = true;
}

let wides = 0;
export function useSidebarClaim(on: () => boolean = () => true) {
  const squeezed = useState("sidebar-squeezed", () => false), owner = useState("sidebar-owner", () => 0);
  const me = ++wides;
  let held = false;
  const release = () => { held = false; nextTick(() => { if (!held && owner.value === me) owner.value = 0; }); };
  watch(on, (now) => {
    if (now === held) return;
    if (!now) return release();
    held = true;
    if (owner.value === 0) squeezed.value = true;
    owner.value = me;
  }, { immediate: true });
  onBeforeUnmount(() => { if (held) release(); });
}

export const useNav = () => ({ open: useState("nav-open", () => false), narrow: useState("nav-narrow", () => false) });

export function useReducedMotion() {
  const reduced = ref(false);
  onMounted(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => { reduced.value = mq.matches; };
    sync(); mq.addEventListener("change", sync);
    onBeforeUnmount(() => mq.removeEventListener("change", sync));
  });
  return reduced;
}

export function useNavDrawer() {
  const nav = useNav();
  const route = useRoute();
  onMounted(() => {
    const mq = window.matchMedia("(max-width: 900px)");
    const sync = () => { nav.narrow.value = mq.matches; if (!mq.matches) nav.open.value = false; };
    sync(); mq.addEventListener("change", sync);
    onBeforeUnmount(() => mq.removeEventListener("change", sync));
  });
  watch(() => route.fullPath, () => (nav.open.value = false));
  watch(nav.open, async (o) => {
    await nextTick();
    if (o) document.querySelector<HTMLElement>("#rail .rail__fold")?.focus();
    else document.getElementById("nav-menu")?.focus();
  });
  // Only while the drawer is open: a shortcut that matches stops the key (preventDefault), and a dialog of another part (a panel, a modal)
  // closes on Escape only if nobody stopped it.
  defineShortcuts(computed(() => ({ escape: nav.open.value ? () => { nav.open.value = false; } : undefined })));
  return nav;
}

export const useAside = () => {
  const owner = useState("aside-owner", () => 0), open = useState("aside-open", () => false), narrow = useState("aside-narrow", () => false);
  const folded = useState("aside-folded", () => false), squeezed = useState("aside-squeezed", () => false);
  const show = useState<{ name: string } | null>("aside-show", () => null);
  return { owner, open, narrow, folded, squeezed, show };
};

export const asideFolded = (aside: ReturnType<typeof useAside>) => aside.folded.value || aside.squeezed.value;

export function asideToggle(aside: ReturnType<typeof useAside>) {
  if (asideFolded(aside)) { aside.folded.value = false; aside.squeezed.value = false; } else aside.folded.value = true;
}

export function asideFocus(aside: Pick<ReturnType<typeof useAside>, "squeezed">) {
  aside.squeezed.value = !aside.squeezed.value;
}

export function asideShow(aside: Pick<ReturnType<typeof useAside>, "show">, name: string) {
  aside.show.value = { name };
}

export function useAsideDrawer() {
  const aside = useAside();
  const route = useRoute();
  const pref = usePref<boolean>("debussy-aside-folded", false);
  const recall = () => { aside.folded.value = pref.value; };
  if (hydrates(useNuxtApp())) onMounted(recall); else recall();   // the rail as the payload says it was drawn: a page the browser kept (Back) was, from the cookies of its time
  watch(aside.folded, (f) => (pref.value = f));
  onMounted(() => {
    const mq = window.matchMedia("(max-width: 1100px)");
    const sync = () => { aside.narrow.value = mq.matches; if (!mq.matches) aside.open.value = false; };
    sync(); mq.addEventListener("change", sync);
    onBeforeUnmount(() => mq.removeEventListener("change", sync));
  });
  watch(() => route.fullPath, () => (aside.open.value = false));
  watch(aside.open, async (o) => {
    await nextTick();
    if (o) document.querySelector<HTMLElement>("#page-rail .page__close")?.focus();
    else document.getElementById("aside-menu")?.focus();
  });
  defineShortcuts(computed(() => ({ escape: aside.open.value ? () => { aside.open.value = false; } : undefined })));
  return aside;
}

/** The window's width: what the browser last said of it at the server and while a page hydrates (nothing at its very first view), what it is from then on. */
export const useDrawnWidth = () => useState<number | null>("window-width", () => Number(useCookie<number | null>("debussy-width", { default: () => null }).value) || null);

export function useWindowWidth() {
  const said = useCookie<number | null>("debussy-width", { default: () => null, maxAge: A_YEAR }), drawn = useDrawnWidth();
  let later: ReturnType<typeof setTimeout> | undefined;
  const sync = () => { drawn.value = window.innerWidth; if (said.value !== window.innerWidth) said.value = window.innerWidth; };
  const settled = () => { clearTimeout(later); later = setTimeout(sync, 200); };   // a window being dragged writes once, at rest
  onMounted(() => { sync(); window.addEventListener("resize", settled); });
  onBeforeUnmount(() => { clearTimeout(later); window.removeEventListener("resize", settled); });
}

let owners = 0;
export function useAsideClaim(needs = 0) {
  const aside = useAside();
  const me = ++owners;
  aside.owner.value = me;
  const drawn = hydrates(useNuxtApp());   // the page measures its room once mounted
  if (!drawn) aside.squeezed.value = false;
  if (needs && !drawn) aside.squeezed.value = railSqueezedIn(useDrawnWidth().value, useSidebar().folded.value, needs) ?? false;
  onBeforeUnmount(() => { if (aside.owner.value === me) { aside.owner.value = 0; aside.open.value = false; aside.squeezed.value = false; } });
  return aside;
}

export function useAppearance() {
  const paletteCookie = useCookie<string | null>("debussy-palette", { default: () => null, maxAge: A_YEAR });
  const styleCookie = useCookie<string | null>("debussy-style", { default: () => null, maxAge: A_YEAR });
  const curtainCookie = useCookie<string | null>("debussy-curtain", { default: () => null, maxAge: A_YEAR });
  const gateway = useGateway();
  const read = <T>(what: "palettes" | "styles", chosen: string | null) => useRead<T[], T[]>(what, () => gateway<T[]>(`/api/${what}`).catch(() => []), {
    default: () => [], lazy: true, immediate: isLibrary(chosen),
  });
  const pulledPalettes = read<PulledPalette>("palettes", paletteCookie.value), pulledStyles = read<PulledStyle>("styles", styleCookie.value);
  const known = computed(() => pulledPalettes.data.value ?? []), knownStyles = computed(() => pulledStyles.data.value ?? []);
  const palette = computed<PaletteId>({ get: () => paletteOr(paletteCookie.value, known.value), set: (v) => (paletteCookie.value = paletteOr(v, known.value)) });
  const style = computed<StyleId>({ get: () => styleOr(styleCookie.value, knownStyles.value), set: (v) => (styleCookie.value = styleOr(v, knownStyles.value)) });
  const curtain = computed<CurtainId>({ get: () => curtainOr(curtainCookie.value), set: (v) => (curtainCookie.value = curtainOr(v)) });
  const head = computed(() => paletteHead(palette.value, known.value));
  const shape = computed(() => styleHead(style.value, knownStyles.value));
  useHead({ htmlAttrs: { "data-palette": () => head.value.palette, "data-style": () => shape.value.style, "data-curtain": () => curtain.value, style: () => head.value.style + shape.value.vars } });
  if (import.meta.server) useHead({ link: () => fontLinks(shape.value.fonts, latin) });
  const label = useLabel();
  const usable = <P extends { word: string; name: string; state: string; problem: string }>(pulled: readonly P[], ok: (id: string) => boolean = () => true) =>
    pulled.filter((p) => p.state === "pulled" && !p.problem && ok(libraryId(p.word))).map((p) => ({ id: libraryId(p.word), label: p.name || p.word, hint: undefined }));
  const palettes = computed(() => [...PALETTES.map((p) => ({ id: p.id as PaletteId, label: p.label, hint: label(p.hint) })), ...usable(known.value)]);
  const styleList = computed(() => [
    ...STYLES.map((s) => ({ id: s.id as StyleId, label: s.label, hint: label(s.hint) })),
    ...usable(knownStyles.value, (id) => isStyle(id, knownStyles.value)),   // a pulled style whose base the console has not is not offered
  ]);
  const loadPulled = () => Promise.all([pulledPalettes.refresh(), pulledStyles.refresh()]);
  return { palette, palettes, style, styles: styleList, curtain, curtains: CURTAINS.map((c) => ({ id: c.id, label: label(c.label) })), loadPulled };
}

/** The font a document is read in, named in the head of a page its server draws with one, beside those of its style. */
export function useReadingFont(when: () => boolean) {
  if (import.meta.server) useHead({ link: () => (when() ? fontLinks([READING_FONT], latin) : []) });
}

export function useMode() {
  const colorMode = useColorMode();
  const mode = computed<ModeId>({ get: () => modeOr(colorMode.preference), set: (v) => (colorMode.preference = v) });
  const label = useLabel();
  const modes = computed(() => MODES.map((m) => ({ id: m.id, label: label(m.label), hint: "hint" in m ? label(m.hint) : undefined })));
  return { mode, modes };
}

/** The icons of a folded rail, one a section. A region says its section once its reads have come: the server draws those there by the next turn, and says which, for the page to hydrate onto them
 *  whenever its own are set up; once it is there, it draws its own. */
export function useRailIcons(sections: () => readonly RailSection[], server: boolean = import.meta.server) {
  const drawn = useState<RailIcon[]>("rail-icons", () => []);
  const own = ref(!server && !hydrates(useNuxtApp()));
  if (server) onServerPrefetch(async () => {
    await new Promise((turn) => setTimeout(turn, 0));
    drawn.value = sections().map(({ name, icon, title, flag, alert }) => ({ name, icon, title, flag, alert }));
  });
  onMounted(() => { own.value = true; });
  return computed<readonly RailIcon[]>(() => (own.value ? sections() : drawn.value));
}

export const useCrumbNames = () => useState<Record<string, string>>("crumb-names", () => ({}));

/** The whole trail a page draws when its route's crumbs are not enough (a session's depends on the card it belongs to), with the path
 * it was drawn for: another page's trail is never shown on this one. */
export const useCrumbTrail = () => useState<{ path: string; crumbs: Crumb[] } | null>("crumb-trail", () => null);

export function useCrumbs(trail: MaybeRefOrGetter<Crumb[] | undefined>) {
  const state = useCrumbTrail(), route = useRoute();
  saying(() => {
    const crumbs = toValue(trail);
    state.value = crumbs ? { path: route.path, crumbs } : null;
  });
}

/** `effect`, watched at once, or once the page is mounted when it hydrates: the header hydrates after the page is set up, onto what the server drew. On the server, done as the header is drawn. */
function saying(effect: () => void) {
  if (import.meta.server) return naming().say(effect);
  if (useNuxtApp().isHydrating) onMounted(() => { watchEffect(effect); });
  else watchEffect(effect);
}

const NAMING = new WeakMap<object, ReturnType<typeof pageNaming>>();   // of each request the server draws
function naming() {
  const app = useNuxtApp(), held = NAMING.get(app) ?? pageNaming();
  NAMING.set(app, held);
  return held;
}
/** The frame of a page (AppPage) is set up once its page is: the server then draws the crumbs that wait for what it says (`useCrumbsDrawn`). */
export const usePageThere = () => { if (import.meta.server) naming().there(); };
/** The header, which the server sets up before the page, draws the crumbs once the page has said them, or failed: Vue looks at the page, and at its failure, once the header is drawn. */
export function useCrumbsDrawn() {
  if (!import.meta.server) return;
  const page = naming();
  useNuxtApp().hook("vue:error", page.there);
  onServerPrefetch(page.drawn);
}

/** A page names a value of its route for its crumbs: a session's page is reached by its id, and its crumb says its name. */
export function useCrumbName(value: MaybeRefOrGetter<string>, name: MaybeRefOrGetter<string | undefined>) {
  const names = useCrumbNames();
  saying(() => {
    const v = toValue(value), n = toValue(name);
    if (v && n && names.value[v] !== n) names.value = { ...names.value, [v]: n };
  });
}
