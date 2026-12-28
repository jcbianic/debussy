// `nuxt prepare`, unless it last ran on the same files and .nuxt/ still holds what it left there: the names that the lint, the tests and the type check read, all three of which may
// then run side by side.
import { spawnSync } from "node:child_process";
import { delimiter, resolve } from "node:path";
import { MAPS, TYPES, unlessDone } from "../lint/cache.mjs";

const ROOT = resolve(import.meta.dirname, "..");
const LAYERS = (process.env.DEBUSSY_CONSOLE_LAYERS ?? "").split(delimiter).filter(Boolean);

await unlessDone("nuxt-types", { folders: [".", ...LAYERS], made: [MAPS, TYPES] }, () =>
  spawnSync("node_modules/.bin/nuxt", ["prepare"], { cwd: ROOT, stdio: "inherit" }).status === 0);
