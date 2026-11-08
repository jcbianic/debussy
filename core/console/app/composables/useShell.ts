// La coque : barre latérale repliable, tiroir de navigation en largeur étroite, skin. Utilisés par le layout seul (il les passe en props).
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

/** Le skin actif (cookie), posé sur <html data-skin>. Une valeur mémorisée devenue inconnue retombe sur le skin par défaut. */
export function useSkin() {
  const stored = usePref<string>("debussy-skin", DEFAULT_SKIN);
  const skin = computed<SkinId>({ get: () => skinOr(stored.value), set: (v) => (stored.value = skinOr(v)) });
  useHead({ htmlAttrs: { "data-skin": skin } });
  return { skin, skins: SKINS };
}
