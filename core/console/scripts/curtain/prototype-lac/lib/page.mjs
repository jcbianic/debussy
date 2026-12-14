// The studio's page: the curtain exactly as the console draws it (the repository's own string builder and stylesheets), around any scene file.
import { readFileSync } from "node:fs";
export const C = "/home/user/debussy/core/console";
const { curtainHtml } = await import(`${C}/app/utils/curtain.ts`);
export const baseCss = () => readFileSync(`${C}/app/assets/css/components/curtain.css`, "utf8") + readFileSync(`${C}/app/assets/css/theme/curtain.css`, "utf8");
export const WORDS = { status: "Debussy redémarre…", slow: "Cela prend plus de temps que d'habitude.", name: null, by: null, listen: { label: "Écouter Clair de lune", where: "sur Spotify" } };
/** One whole HTML document. `mode`: dark|light; `motion`: still|animated; `ui`: wait (the waiting cartouche) | none; `css`: more rules; `body`: more markup after the curtain. */
/** `world`: the whole 480x432 world at 3x from the top left corner, whatever the window (a 1440x1296 window shows it all): the studio's own view, never the console's. */
export function pageHtml(scene, { mode = "dark", motion = "still", ui = "wait", css = "", body = "", words = WORDS, world = false } = {}) {
  if (world) css = `.curtain{--sk-sw:1440px}.curtain__world{left:0;top:0}` + css;
  const hide = (ui === "none" ? ".curtain__cartouche{display:none}" : "") + (motion === "still" ? ".curtain{animation:none}" : "");
  return `<!doctype html><html class="${mode === "dark" ? "dark" : ""}"${motion === "still" ? ' data-curtain="still"' : ""}><head><meta charset="utf-8"><style>html,body{margin:0}${baseCss()}${hide}${css}</style></head><body>${curtainHtml(scene, words)}${body}</body></html>`;
}
