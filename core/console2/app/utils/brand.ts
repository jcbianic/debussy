// La marque de la console : celle de l'instance (snapshot.brand), à défaut celle de Debussy (démo, cœur muet, instance sans marque).
export const DEFAULT_BRAND_ICON = "/debussy.svg";
export const DEFAULT_BRAND_NAME = "Debussy";

type Branded = { brand?: { name: string; icon: string } } | null | undefined;

export const brandIconOf = (snapshot: Branded): string => snapshot?.brand?.icon ?? DEFAULT_BRAND_ICON;

// Le nom affiché (barre latérale, Accueil, titres d'onglet) : un nom vide vaut l'absence.
export const brandNameOf = (snapshot: Branded): string => snapshot?.brand?.name || DEFAULT_BRAND_NAME;

// Le <link rel="icon"> posé dans le <head> (useHead).
export const brandHead = (snapshot: Branded) => ({ link: [{ rel: "icon" as const, href: brandIconOf(snapshot) }] });
