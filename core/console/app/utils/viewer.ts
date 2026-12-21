export const VIEWER_ZOOMS = [25, 50, 75, 100, 150, 200, 300, 400] as const;
export const VIEWER_ZOOM_DEFAULT = 100;
export const viewerZoomed = (zoom: number, by: 1 | -1 | 0) => by === 0 ? VIEWER_ZOOM_DEFAULT : VIEWER_ZOOMS[Math.min(VIEWER_ZOOMS.length - 1, Math.max(0, VIEWER_ZOOMS.indexOf(zoom as 100) + by))]!;

export const viewerStepped = (index: number, by: 1 | -1, count: number) => (index + by + count) % count;
