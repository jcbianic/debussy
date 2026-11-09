// The shell: the foldable sidebar, the navigation drawer at narrow width, the skin and the mode, used by the layout alone (it passes them as
// props); and the panel of a page's rail: AppPage declares it (useAsideClaim), the layout holds its behaviour and shows its button.
export const useSidebar = () => {
  const collapsed = usePref<boolean>("debussy-sidebar-collapsed", false);
  return { collapsed, toggle: () => (collapsed.value = !collapsed.value) };
};

export const useNav = () => ({ open: useState("nav-open", () => false), narrow: useState("nav-narrow", () => false) });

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
  defineShortcuts({ escape: () => { if (nav.open.value) nav.open.value = false; } });
  return nav;
}

/** The rail's panel: the page that carries it (0: none), open or not, and whether it is a panel (narrow width) or a column. */
export const useAside = () => ({ owner: useState("aside-owner", () => 0), open: useState("aside-open", () => false),
  narrow: useState("aside-narrow", () => false) });

/** For the layout: under 1100 px a page's rail is a panel; it closes on every navigation and with Escape, and gives the focus back to its button. */
export function useAsideDrawer() {
  const aside = useAside();
  const route = useRoute();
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
  defineShortcuts({ escape: () => { if (aside.open.value) aside.open.value = false; } });
  return aside;
}

let owners = 0;
/** For AppPage: a page that has a rail declares it to the shell while it is mounted; from one page to the next, the next one takes it over before the previous one leaves. */
export function useAsideClaim() {
  const aside = useAside();
  const me = ++owners;
  aside.owner.value = me;
  onBeforeUnmount(() => { if (aside.owner.value === me) { aside.owner.value = 0; aside.open.value = false; } });
  return aside;
}

/** The active skin (cookie), set on <html data-skin>. A remembered value that became unknown falls back to the default skin. */
export function useSkin() {
  const stored = usePref<string>("debussy-skin", DEFAULT_SKIN);
  const skin = computed<SkinId>({ get: () => skinOr(stored.value), set: (v) => (stored.value = skinOr(v)) });
  useHead({ htmlAttrs: { "data-skin": skin } });
  return { skin, skins: SKINS };
}

/** The light or dark mode, or the system's: @nuxtjs/color-mode remembers it and sets it on <html>. */
export function useMode() {
  const colorMode = useColorMode();
  const mode = computed<ModeId>({ get: () => modeOr(colorMode.preference), set: (v) => (colorMode.preference = v) });
  return { mode, modes: MODES };
}
