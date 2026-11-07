// La visionneuse des captures de preuve (proposition 2026-11-03-d9) : la logique du zoom, pure.
// Échelle 1 = taille naturelle de l'image ; « ajuster » = l'image entière dans la fenêtre, jamais agrandie au-delà de 1.

export const ZOOM_MAX = 4;
export const ZOOM_STEP = 1.25;
const ZOOM_FLOOR = 0.05;

// L'échelle qui fait tenir l'image entière dans la fenêtre (au plus 1 : une petite image reste à sa taille).
export function fitScale(natW: number, natH: number, viewW: number, viewH: number): number {
  if (!(natW > 0) || !(natH > 0) || !(viewW > 0) || !(viewH > 0)) return 1;
  return Math.min(1, viewW / natW, viewH / natH);
}

// Bornes : pas plus petit que l'ajustement (ni que 1 si l'image tient déjà), pas plus grand que ZOOM_MAX.
export function clampZoom(z: number, fit: number): number {
  const lo = Math.max(ZOOM_FLOOR, Math.min(fit, 1));
  if (!Number.isFinite(z)) return lo;
  return Math.min(ZOOM_MAX, Math.max(lo, z));
}

// Un cran de + (dir > 0) ou de − (dir < 0), borné.
export const zoomStep = (z: number, dir: number, fit: number): number => clampZoom(dir > 0 ? z * ZOOM_STEP : z / ZOOM_STEP, fit);

// Molette : un zoom continu, proportionnel au défilement (une souris par lignes, un pavé tactile par pixels), borné.
export function wheelZoom(z: number, deltaY: number, deltaMode: number, fit: number): number {
  const k = deltaMode === 1 ? 0.05 : deltaMode === 2 ? 0.5 : 0.002;
  return clampZoom(z * Math.exp(-Math.max(-200, Math.min(200, deltaY)) * k), fit);
}

// Défilement qui garde sous le pointeur le même point de l'image quand l'échelle passe de `from` à `to`.
export function anchorScroll(scroll: number, pointer: number, from: number, to: number): number {
  if (!(from > 0) || !(to > 0)) return scroll;
  return Math.max(0, ((scroll + pointer) * to) / from - pointer);
}

// Image suivante (d = 1) ou précédente (d = -1) d'une série de n captures, en boucle.
export const stepIndex = (i: number, d: number, n: number): number => (n > 0 ? (((i + d) % n) + n) % n : 0);

// L'échelle lue en pourcentage entier, pour le bouton.
export const zoomPercent = (z: number): string => `${Math.round(z * 100)} %`;
