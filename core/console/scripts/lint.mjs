// ESLint over the console and its extensions' console layers, then stylelint over the CSS of both, unless they last passed on the same files. In one process: the parsers and Nuxt's
// configuration are long to load. The console's ESLint and stylelint keep the result of a file until the file or what it is judged by changes;
// the extensions' files, few, are read each time.
import { globSync, rmSync } from "node:fs";
import { resolve } from "node:path";
import { ESLint } from "eslint";
import stylelint from "stylelint";
import { MAPS, digest, unlessDone } from "../lint/cache.mjs";

const EXTENSIONS = "../../extensions/*/debussy_*/console";
process.chdir(resolve(import.meta.dirname, ".."));   // Nuxt's configuration looks for TypeScript from there

/* A warning fails too. */
async function eslint(files, options) {
  const linter = new ESLint(options);
  const results = await linter.lintFiles(files);
  process.stdout.write(await (await linter.loadFormatter()).format(results));
  return results.every((r) => !r.errorCount && !r.warningCount);
}

async function css(files) {
  // Of the configuration, stylelint's cache sees what applies to the first file, and no version of a package.
  const cacheLocation = `node_modules/.cache/stylelint/${digest(new URL("../stylelint.config.mjs", import.meta.url)).slice(0, 16)}/`;
  const { report, errored } = await stylelint.lint({ files, formatter: "string", allowEmptyInput: true, cache: true, cacheStrategy: "content", cacheLocation });
  if (errored) rmSync(cacheLocation, { recursive: true });   // it holds as clean a file whose one fault is a rule that stylelint does not know, and says it once
  process.stdout.write(report);
  return !errored;
}

await unlessDone("lint", { folders: [".", ...globSync(EXTENSIONS)], sources: [MAPS, "../../.gitignore"] }, async () => [
  await eslint(["."], { cache: true, cacheStrategy: "content", cacheLocation: "node_modules/.cache/eslint/" }),
  // The extensions' console layers sit outside this folder and have their own configuration, the i18n rules alone.
  await eslint(["*/debussy_*/console/**/*.{vue,ts}"], { cwd: resolve("../../extensions"), overrideConfigFile: resolve("eslint.extensions.config.mjs"), errorOnUnmatchedPattern: false }),
  await css(["app/assets/css/**/*.css", "e2e/probe/**/*.css", `${EXTENSIONS}/**/*.css`]),
].every(Boolean));
