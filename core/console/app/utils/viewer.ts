/** The zoom steps of an image viewer, in per cent of its stage (under 100: zoomed out, a tall image seen whole), and the next one up or down (the ends hold; 0: back to 100). */
export const VIEWER_ZOOMS = [25, 50, 75, 100, 150, 200, 300, 400] as const;
export const VIEWER_ZOOM_DEFAULT = 100;
export const viewerZoomed = (zoom: number, by: 1 | -1 | 0) => by === 0 ? VIEWER_ZOOM_DEFAULT : VIEWER_ZOOMS[Math.min(VIEWER_ZOOMS.length - 1, Math.max(0, VIEWER_ZOOMS.indexOf(zoom as 100) + by))]!;

/** The index `by` steps from `index` among `count` images, going round. */
export const viewerStepped = (index: number, by: 1 | -1, count: number) => (index + by + count) % count;
