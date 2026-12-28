// What the console's scripts keep in node_modules/.cache/ from one run to the next, and what it depends on.
import { createHash, randomUUID } from "node:crypto";
import { globSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { dirname, relative, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const ROOT = resolve(import.meta.dirname, "..");
const INSTALLED = new URL("../node_modules/.pnpm/lock.yaml", import.meta.url);

/* The names, and ESLint's configuration, that the lint and the tests read in what Nuxt writes (eslint.config.mjs, lint/nuxt-maps.mjs). */
export const MAPS = ".nuxt/{eslint.config.mjs,imports.d.ts,components.d.ts}";
/* The types it writes there, which the type check reads: not the one ESLint adds. */
export const TYPES = ".nuxt/{!(eslint-typegen).d.ts,types/*.d.ts,tsconfig.json}";

/* Changes with the packages installed, and with these files (a URL) and values. */
export function digest(...parts) {
  const hash = createHash("sha256");
  for (const part of [INSTALLED, ...parts]) {
    const content = part instanceof URL ? readFileSync(part) : JSON.stringify(part);
    hash.update(`${content.length}:`).update(content);
  }
  return hash.digest("hex");
}

/* All the files of a folder but those installed, built or written by Nuxt. Its dotfiles too, which ESLint reads: a glob leaves them out, and takes a folder named `[id]` for a pattern. */
const filesOf = (folder) => readdirSync(folder, { withFileTypes: true }).filter(({ name }) => !/^(node_modules|\.nuxt|\.output.*)$/.test(name))
  .flatMap((entry) => (entry.isDirectory() ? filesOf(resolve(folder, entry.name)) : resolve(folder, entry.name)));

/* Runs `run`, which says whether it succeeded, unless it last did on the same files: those it reads, all of `folders` and the globs `sources`, and those it writes, the globs `made`, as it left them. */
export async function unlessDone(name, { folders = [], sources = [], made = [], root = ROOT }, run) {
  const read = (whole, globs) => {
    try {
      const files = [...whole.flatMap((folder) => filesOf(resolve(root, folder))), ...globSync(globs, { cwd: root }).map((file) => resolve(root, file))].sort();
      return digest([process.version, process.env.NODE_ENV, process.env.DEBUSSY_CONSOLE_LAYERS], ...files.flatMap((file) => [relative(root, file), pathToFileURL(file)]));
    } catch { return randomUUID(); }   // a file gone meanwhile, a link to a folder or to nothing: what the check reads is not known, so it is the same as no other time
  };
  const kept = resolve(root, "node_modules/.cache/done", name);
  const before = read(folders, sources);
  let last = "";
  try { last = readFileSync(kept, "utf8"); } catch { /* not once yet */ }
  if (last === before + read([], made)) return console.log(`${name}: done already on these very files`);
  if (!await run()) return void (process.exitCode = 1);
  if (read(folders, sources) !== before) return;   // one changed meanwhile: which text of it was read is not known
  mkdirSync(dirname(kept), { recursive: true });
  writeFileSync(kept, before + read([], made));
}
