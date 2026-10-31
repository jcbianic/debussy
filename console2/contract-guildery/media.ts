// Les chemins de démo d'une fiche de PR (bridge/review/..., relatifs au HOME) : la liste blanche partagée par le relais Nitro et la page.
// Pure. La passerelle (media.py) la refait de son côté : c'est la dernière barrière.
export const MEDIA_PATH = /^bridge\/review\/[A-Za-z0-9][A-Za-z0-9._-]*(\/[A-Za-z0-9][A-Za-z0-9._-]*)*$/;
export const MEDIA_TYPES: Record<string, string> = { png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", gif: "image/gif", webp: "image/webp", webm: "video/webm", mp4: "video/mp4" };

export const mediaTypeOf = (path: string): string | undefined => MEDIA_TYPES[path.slice(path.lastIndexOf(".") + 1).toLowerCase()];
export const isMediaPath = (path: unknown): path is string =>
  typeof path === "string" && path.length <= 300 && MEDIA_PATH.test(path) && !path.split("/").some((s) => s === ".." || s.startsWith(".")) && mediaTypeOf(path) !== undefined;
