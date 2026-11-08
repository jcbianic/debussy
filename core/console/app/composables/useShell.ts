// La coque : barre latérale repliable, tiroir de navigation en largeur étroite, skin et mode, utilisés par le layout seul (il les passe en props) ;
// et le panneau du rail d'une page : AppPage le déclare (useAsideClaim), le layout en tient le comportement et montre son bouton.
export const useSidebar = () => {
  const collapsed = usePref<boolean>("debussy-sidebar-collapsed", false);
  return { collapsed, toggle: () => (collapsed.value = !collapsed.value) };
};

export const useNav = () => ({ open: useState("nav-open", () => false), narrow: useState("nav-narrow", () => false) });

/** La navigation devient un tiroir sous 900 px ; il se ferme à chaque navigation et avec Échap, et rend le focus à son bouton. */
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

/** Le panneau du rail : la page qui le porte (0 : aucune), ouvert ou non, et s'il est un panneau (largeur étroite) ou une colonne. */
export const useAside = () => ({ owner: useState("aside-owner", () => 0), open: useState("aside-open", () => false),
  narrow: useState("aside-narrow", () => false) });

/** Pour le layout : sous 1100 px le rail d'une page est un panneau ; il se ferme à chaque navigation et avec Échap, et rend le focus à son bouton. */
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
/** Pour AppPage : une page qui a un rail le déclare à la coque tant qu'elle est montée ; d'une page à l'autre, la suivante le reprend avant que la précédente parte. */
export function useAsideClaim() {
  const aside = useAside();
  const me = ++owners;
  aside.owner.value = me;
  onBeforeUnmount(() => { if (aside.owner.value === me) { aside.owner.value = 0; aside.open.value = false; } });
  return aside;
}

/** Le skin actif (cookie), posé sur <html data-skin>. Une valeur mémorisée devenue inconnue retombe sur le skin par défaut. */
export function useSkin() {
  const stored = usePref<string>("debussy-skin", DEFAULT_SKIN);
  const skin = computed<SkinId>({ get: () => skinOr(stored.value), set: (v) => (stored.value = skinOr(v)) });
  useHead({ htmlAttrs: { "data-skin": skin } });
  return { skin, skins: SKINS };
}

/** Le mode clair, sombre ou celui du système : @nuxtjs/color-mode le mémorise et le pose sur <html>. */
export function useMode() {
  const colorMode = useColorMode();
  const mode = computed<ModeId>({ get: () => modeOr(colorMode.preference), set: (v) => (colorMode.preference = v) });
  return { mode, modes: MODES };
}
