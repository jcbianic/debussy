// `pnpm lint` runs the console's ESLint, then the extensions' (scripts/lint.mjs): one of them alone may write a given file.
import { test } from "node:test";
import assert from "node:assert/strict";
import { cpSync, mkdtempSync, readdirSync, rmSync, symlinkSync } from "node:fs";
import fs from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { ESLint } from "eslint";

const ROOT = resolve(import.meta.dirname, "..");
const EXTENSIONS = resolve(ROOT, "../../extensions");

// Were the two to write the rules' types, .nuxt/eslint-typegen.d.ts, each would undo the other's at every lint. The
// configuration is run from a copy, whose .nuxt/ holds nothing else: the tests of lint/, beside this one, run the console's ESLint, which writes the true one.
test("the extensions' ESLint writes nothing in .nuxt/: the rules' types are the console's ESLint's to write", async (t) => {
  const asked = t.mock.method(fs, "writeFile");   // what writes the types does not wait for them: they may come after the folder is read
  const home = mkdtempSync(join(tmpdir(), "debussy-lint-"));
  try {
    for (const file of ["eslint.extensions.config.mjs", ".nuxt/eslint.config.mjs"]) cpSync(join(ROOT, file), join(home, file));
    for (const folder of ["lint", "node_modules"]) symlinkSync(join(ROOT, folder), join(home, folder));
    const linter = new ESLint({ cwd: EXTENSIONS, overrideConfigFile: join(home, "eslint.extensions.config.mjs") });
    const [{ messages }] = await linter.lintText("<template>\n  <p>Bonjour</p>\n</template>\n", { filePath: join(EXTENSIONS, "some/debussy_some/console/app/components/Bad.vue") });
    assert.deepEqual(messages.map((m) => m.ruleId), ["@intlify/vue-i18n/no-raw-text"], "it did lint");
    assert.deepEqual(asked.mock.calls.map((c) => String(c.arguments[0])), []);
    assert.deepEqual(readdirSync(join(home, ".nuxt")), ["eslint.config.mjs"]);
  } finally {
    rmSync(home, { recursive: true, force: true });
  }
});
