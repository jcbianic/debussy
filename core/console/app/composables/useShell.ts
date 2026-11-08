// La coque : barre latérale repliable, tiroir de navigation en largeur étroite, skin.
export const useSidebar = () => {
  const collapsed = usePref<boolean>("debussy-sidebar-collapsed", false);
  return { collapsed, toggle: () => (collapsed.value = !collapsed.value) };
};

export const useNav = () => ({ open: useState("nav-open", () => false), narrow: useState("nav-narrow", () => false) });

export function useSkin() {
  const skin = usePref<"strip" | "partition">("debussy-skin", "strip");
  useHead({ htmlAttrs: { "data-skin": skin } });
  return skin;
}
