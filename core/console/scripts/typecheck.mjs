// Vue's type checker over the console and the layers `debussy start` adds to it, unless it last passed on the same files. It keeps what it learnt of each file (`--incremental`): of a
// change it checks again what the change reaches.
import { spawnSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { delimiter, resolve } from "node:path";
import { digest, unlessDone } from "../lint/cache.mjs";
import { lightened } from "../lint/names.mjs";

const ROOT = resolve(import.meta.dirname, "..");
const LAYERS = (process.env.DEBUSSY_CONSOLE_LAYERS ?? "").split(delimiter).filter(Boolean);
const KEPT = resolve(ROOT, "node_modules/.cache/typecheck");
/* An unknown component is an error, where it would take any prop. */
const CONFIG = { extends: "./tsconfig.json", vueCompilerOptions: { checkUnknownComponents: true } };

for (const signal of ["SIGINT", "SIGTERM"]) process.once(signal, () => process.exit(1));   // a signal left to itself ends the check without its `exit`, which gives the editor its types back
await unlessDone("typecheck", { folders: [".", ...LAYERS] }, () => {
  process.on("exit", lightened(resolve(ROOT, ".nuxt"), [ROOT, ...LAYERS]));
  writeFileSync(resolve(ROOT, ".nuxt/tsconfig.check.json"), JSON.stringify(CONFIG));
  mkdirSync(KEPT, { recursive: true });
  // One memory for each set of options and packages: TypeScript sees that its own change, not that Vue's do.
  const memory = resolve(KEPT, `${digest([process.version, CONFIG, LAYERS]).slice(0, 16)}.tsbuildinfo`);
  return spawnSync("node_modules/.bin/vue-tsc", ["--noEmit", "-p", ".nuxt/tsconfig.check.json", "--incremental", "--tsBuildInfoFile", memory], { cwd: ROOT, stdio: "inherit" }).status === 0;
});
