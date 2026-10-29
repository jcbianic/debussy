export type Skin = "strip" | "partition";
export const SKINS: { id: Skin; label: string; note: string }[] = [
  { id: "strip", label: "Strip", note: "Bandes de progression : dense, factuel" },
  { id: "partition", label: "Partition", note: "Mesures et notes : calme, éditorial" },
];

export function useSkin() {
  const skin = useCookie<Skin>("debussy-skin", { default: () => "strip", maxAge: 60 * 60 * 24 * 365 });
  // ?skin= et ?mode= servent aux liens de démonstration et aux captures ; ils ne s'écrivent nulle part ailleurs.
  const route = useRoute();
  const q = route.query.skin;
  if (q === "strip" || q === "partition") skin.value = q;
  const mode = route.query.mode;
  if (mode === "dark" || mode === "light") useColorMode().preference = mode;
  useHead({ htmlAttrs: { "data-skin": skin } });
  return skin;
}
