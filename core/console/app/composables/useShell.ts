// The shell: the foldable sidebar, the navigation drawer at narrow width, the palette, the style and the mode, used by the layout alone (it passes them as
// props); and a page's rail: AppPage declares it (useAsideClaim), the layout holds its behaviour (panel, fold) and shows its button; its
// sections (BaseFold) declare themselves to it, and the folded rail shows their icons (utils/rail.ts).
import { railSqueezedIn } from "../utils/rail.ts";

const A_YEAR = 60 * 60 * 24 * 365;   // as usePref remembers

/** The sidebar: folded by the Director's choice (`collapsed`, remembered) or for the page's room (`squeezed`: a page that asks for it, AppPage's
 *  `wide`; never remembered: a full load starts from his choice; lifted by the Director alone). `wide`: whether the route asks for that room (its meta): the layout
 *  draws before the page's setup runs, so the fold is read from the route, for the server's render and the browser's to be one; it holds at any
 *  width (the rail's panel, under 1100 px, leaves the sidebar folded too: no second switch once mounted). */
export const useSidebar = (wide: () => boolean = () => false) => {
  const collapsed = usePref<boolean>("debussy-sidebar-collapsed", false);
  const squeezed = useState("sidebar-squeezed", () => wide());
  const sidebar = { collapsed, squeezed };
  return { collapsed, squeezed, folded: computed(() => sidebarFolded(sidebar)), toggle: () => sidebarToggle(sidebar) };
};

/** Whether the sidebar is drawn folded: by the Director's choice, or for the page's room. */
export const sidebarFolded = (sidebar: { collapsed: { value: boolean }; squeezed: { value: boolean } }) => sidebar.collapsed.value || sidebar.squeezed.value;

/** The sidebar's button: unfolds a sidebar folded either way (the Director's unfold also lifts the fold for room, which is never remembered), folds an open one. */
export function sidebarToggle(sidebar: { collapsed: { value: boolean }; squeezed: { value: boolean } }) {
  if (sidebarFolded(sidebar)) { sidebar.collapsed.value = false; sidebar.squeezed.value = false; } else sidebar.collapsed.value = true;
}

let wides = 0;
/** For AppPage's `wide` and `railWide`: the page folds the sidebar for its room when it arrives (and `on` holds, always by default). Leaving, or `on` falling, gives the claim back and
 *  never the fold: only the sidebar's button or its shortcut (`sidebarToggle`) unfolds it. The owner keeps the Director's unfold from one folding page to the next (the next claims before
 *  the previous one leaves: the release waits a tick) and lets a page that arrives afresh fold again. `on` keeping its value never writes the fold again. */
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

/** Whether the system asks for less motion (`prefers-reduced-motion: reduce`): false until mounted, then followed. Appearance says so under the waiting screen's choice. */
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

/** The navigation becomes a drawer under 900 px; it closes on every navigation and with Escape, and gives the focus back to its button. */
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

/** A page's rail: the page that carries it (0: none), whether it is a panel (narrow width) or a column, the panel open or not, the column
 *  folded or not (remembered, shared by every page), and folded for room (`squeezed`: the page's content needs the rail's width, AppPage's
 *  `needs`; never remembered, the Director's unfold wins until the room changes). */
export const useAside = () => {
  const owner = useState("aside-owner", () => 0), open = useState("aside-open", () => false), narrow = useState("aside-narrow", () => false);
  const folded = useState("aside-folded", () => false), squeezed = useState("aside-squeezed", () => false);
  const show = useState<{ name: string } | null>("aside-show", () => null);   // a page's request to show one of the rail's sections (`asideShow`), answered by the rail
  return { owner, open, narrow, folded, squeezed, show };
};

/** Whether the rail's column is drawn folded: by the Director's choice, or for the page's room. */
export const asideFolded = (aside: ReturnType<typeof useAside>) => aside.folded.value || aside.squeezed.value;

/** The rail's button: unfolds a rail folded either way (the Director's unfold also lifts the fold for room), folds an open one. */
export function asideToggle(aside: ReturnType<typeof useAside>) {
  if (asideFolded(aside)) { aside.folded.value = false; aside.squeezed.value = false; } else aside.folded.value = true;
}

/** `f`, on a page in focus (the rail's gutter button goes through `asideToggle`, which also lifts `squeezed`): toggles the fold for focus (`squeezed`) and never writes `folded`, the fold the shell remembers. */
export function asideFocus(aside: Pick<ReturnType<typeof useAside>, "squeezed">) {
  aside.squeezed.value = !aside.squeezed.value;
}

/** A page asks the rail to show its section `name` (a `BaseFold`'s): the rail decides how (a popover when it is folded, the panel under 1100 px, the section itself when it is open). Reserved to the core: no extension takes it from the shell's interface. */
export function asideShow(aside: Pick<ReturnType<typeof useAside>, "show">, name: string) {
  aside.show.value = { name };
}

/** For the layout: under 1100 px a page's rail is a panel, opened by the header's button, that closes on every navigation and with Escape
 *  and gives the focus back to that button; above, a column that its own button folds into a gutter and unfolds (the shell remembers it); an icon of the gutter opens a section in a popover, which does not touch this state (AppPageRail). */
export function useAsideDrawer() {
  const aside = useAside();
  const route = useRoute();
  const pref = usePref<boolean>("debussy-aside-folded", false);
  aside.folded.value = pref.value;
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
  defineShortcuts(computed(() => ({ escape: aside.open.value ? () => { aside.open.value = false; } : undefined })));   // only while it is open
  return aside;
}

/** The window's width, told in a cookie (`debussy-width`) at the mount and at every resize: the next draw, the server's too, knows the room a page has (AppPage's `needs`, `useAsideClaim`) before anything is measured. */
export function useWindowWidth() {
  const width = useCookie<number | null>("debussy-width", { default: () => null, maxAge: A_YEAR });
  let later: ReturnType<typeof setTimeout> | undefined;
  const sync = () => { if (width.value !== window.innerWidth) width.value = window.innerWidth; };
  const settled = () => { clearTimeout(later); later = setTimeout(sync, 200); };   // a window being dragged writes once, at rest
  onMounted(() => { sync(); window.addEventListener("resize", settled); });
  onBeforeUnmount(() => { clearTimeout(later); window.removeEventListener("resize", settled); });
}

let owners = 0;
/** For AppPage: a page that has a rail declares it to the shell while it is mounted; from one page to the next, the next one takes it over before the previous one leaves. */
export function useAsideClaim(needs = 0) {
  const aside = useAside();
  const me = ++owners;
  aside.owner.value = me;
  aside.squeezed.value = false;   // a fold for room is the page's that asked it: the next page starts unfolded, and folds again if it needs to
  // `needs` (AppPage's, when no `focus` decides): the window's width, written by the layout in a cookie, tells at the creation, the server's draw too, whether the room is short; the page's measure corrects it at the mount.
  if (needs) {
    const width = useCookie<number | null>("debussy-width", { default: () => null });
    aside.squeezed.value = railSqueezedIn(Number(width.value) || undefined, useSidebar().folded.value, needs) ?? false;   // the sidebar folded for the page's room (`wide`) too
  }
  onBeforeUnmount(() => { if (aside.owner.value === me) { aside.owner.value = 0; aside.open.value = false; aside.squeezed.value = false; } });
  return aside;
}

/** The palette, the style and the waiting screen's mode (cookies), set on <html data-palette data-style data-curtain>, the server's render too. A remembered value that became
 *  unknown falls back to the default of its setting.
 *  A palette or a style the instance pulled from a library is `library:<word>`: it is read from the gateway (`/palettes`, `/styles`), at the
 *  server's render too and only when it is the one chosen (reading the libraries touches git: the list of the others waits for `loadPulled`,
 *  when the Director opens the appearance), and written on <html> as variables of the head, the palette's then the style's (paletteHead,
 *  styleHead: a style's base is its `data-style`), so the first byte already has them. One that vanished is Orbite's, and the cookie keeps the choice. */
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
  const label = useLabel();   // the names of the palettes and styles are theirs; what they say of themselves is the reader's language
  const usable = <P extends { word: string; name: string; state: string; problem: string }>(pulled: readonly P[], ok: (id: string) => boolean = () => true) =>
    pulled.filter((p) => p.state === "pulled" && !p.problem && ok(libraryId(p.word))).map((p) => ({ id: libraryId(p.word), label: p.name || p.word, hint: undefined }));
  const palettes = computed(() => [...PALETTES.map((p) => ({ id: p.id as PaletteId, label: p.label, hint: label(p.hint) })), ...usable(known.value)]);
  const styleList = computed(() => [
    ...STYLES.map((s) => ({ id: s.id as StyleId, label: s.label, hint: label(s.hint) })),
    ...usable(knownStyles.value, (id) => isStyle(id, knownStyles.value)),   // a pulled style whose base the console has not is not offered
  ]);
  /** Reads the palettes and the styles the instance pulled again: when the Director opens the appearance, never polled. */
  const loadPulled = () => Promise.all([pulledPalettes.refresh(), pulledStyles.refresh()]);
  return { palette, palettes, style, styles: styleList, curtain, curtains: CURTAINS.map((c) => ({ id: c.id, label: label(c.label) })), loadPulled };
}

/** The light or dark mode, or the system's: @nuxtjs/color-mode remembers it and sets it on <html>. */
export function useMode() {
  const colorMode = useColorMode();
  const mode = computed<ModeId>({ get: () => modeOr(colorMode.preference), set: (v) => (colorMode.preference = v) });
  const label = useLabel();
  const modes = computed(() => MODES.map((m) => ({ id: m.id, label: label(m.label), hint: "hint" in m ? label(m.hint) : undefined })));
  return { mode, modes };
}

/** The names pages give the values of their route's parameters, which the layout shows in the crumbs (utils/nav.ts). */
export const useCrumbNames = () => useState<Record<string, string>>("crumb-names", () => ({}));

/** The whole trail a page draws when its route's crumbs are not enough (a session's depends on the card it belongs to), with the path
 * it was drawn for: another page's trail is never shown on this one. */
export const useCrumbTrail = () => useState<{ path: string; crumbs: Crumb[] } | null>("crumb-trail", () => null);

/** A page draws its own trail, in place of the crumbs its meta declares, while it gives one (undefined: the declared ones). In the
 * browser only, like `useCrumbName`. */
export function useCrumbs(trail: MaybeRefOrGetter<Crumb[] | undefined>) {
  if (import.meta.server) return;
  const state = useCrumbTrail(), route = useRoute();
  watchEffect(() => {
    const crumbs = toValue(trail);
    state.value = crumbs ? { path: route.path, crumbs } : null;
  });
}

/** A page names a value of its route for its crumbs: a session's page is reached by its id, and its crumb says its name. In the browser
 * only: the server has drawn the header before the page names it, so the crumb says the value first, then the name, without a mismatch. */
export function useCrumbName(value: MaybeRefOrGetter<string>, name: MaybeRefOrGetter<string | undefined>) {
  if (import.meta.server) return;
  const names = useCrumbNames();
  watchEffect(() => {
    const v = toValue(value), n = toValue(name);
    if (v && n && names.value[v] !== n) names.value = { ...names.value, [v]: n };
  });
}
