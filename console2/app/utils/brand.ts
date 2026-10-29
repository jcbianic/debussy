// L'icône de la console : celle de l'instance (snapshot.brand), à défaut celle de Debussy (démo, cœur muet, instance sans marque).
export const DEFAULT_BRAND_ICON = "/debussy.svg";

export const brandIconOf = (snapshot: { brand?: { icon: string } } | null | undefined): string => snapshot?.brand?.icon ?? DEFAULT_BRAND_ICON;

// Le <link rel="icon"> posé dans le <head> (useHead).
export const brandHead = (snapshot: { brand?: { icon: string } } | null | undefined) => ({ link: [{ rel: "icon" as const, href: brandIconOf(snapshot) }] });
