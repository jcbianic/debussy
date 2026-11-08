export type Skin = "strip" | "partition";
export const SKINS: { id: Skin; label: string; note: string }[] = [
  { id: "strip", label: "Strip", note: "Bandes de progression : dense, factuel" },
  { id: "partition", label: "Partition", note: "Mesures et notes : calme, éditorial" },
];

export function useSkin() {
  // ?skin= et ?mode= servent aux liens de démonstration et aux captures ; ils ne s'écrivent nulle part ailleurs.
  const skin = usePref<Skin>("debussy-skin", "strip", { key: "skin", accept: (q) => (q === "strip" || q === "partition" ? q : undefined) });
  const mode = useRoute().query.mode;
  if (mode === "dark" || mode === "light") useColorMode().preference = mode;
  useHead({ htmlAttrs: { "data-skin": skin } });
  return skin;
}
