// `nuxt typecheck`, unless it last passed on the same files and `.nuxt/` still holds the names it then left there, which the lint and the tests read. Nuxt writes its types in .nuxt/, then
// vue-tsc checks the console and the layers `debussy start` adds to it.
import { spawnSync } from "node:child_process";
import { delimiter, resolve } from "node:path";
import { MAPS, unlessDone } from "../lint/cache.mjs";

const ROOT = resolve(import.meta.dirname, "..");
const LAYERS = (process.env.DEBUSSY_CONSOLE_LAYERS ?? "").split(delimiter).filter(Boolean);

await unlessDone("typecheck", { folders: [".", ...LAYERS], made: [MAPS] }, () =>
  spawnSync("node_modules/.bin/nuxt", ["typecheck"], { cwd: ROOT, stdio: "inherit" }).status === 0);
