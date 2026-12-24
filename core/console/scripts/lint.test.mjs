// `pnpm lint` runs the console's ESLint and the extensions' at once (scripts/lint.mjs): one of them alone may write a given file.
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { cpSync, mkdtempSync, readdirSync, rmSync, symlinkSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const ROOT = resolve(import.meta.dirname, "..");

// Were the two to write the rules' types, .nuxt/eslint-typegen.d.ts, the file would keep a piece of each, which the type check cannot parse. The
// configuration is run from a copy, whose .nuxt/ holds nothing else: the tests of lint/, beside this one, run the console's ESLint, which writes the true one.
test("the extensions' ESLint writes nothing in .nuxt/: the rules' types are the console's ESLint's to write", () => {
  const home = mkdtempSync(join(tmpdir(), "debussy-lint-"));
  try {
    for (const file of ["eslint.extensions.config.mjs", ".nuxt/eslint.config.mjs"]) cpSync(join(ROOT, file), join(home, file));
    for (const folder of ["lint", "node_modules"]) symlinkSync(join(ROOT, folder), join(home, folder));
    const { status, stdout, stderr } = spawnSync(join(ROOT, "node_modules/.bin/eslint"),
      ["-c", join(home, "eslint.extensions.config.mjs"), "--stdin", "--stdin-filename", "some/debussy_some/console/app/components/Bad.vue"],
      { cwd: resolve(ROOT, "../../extensions"), input: "<template>\n  <p>Bonjour</p>\n</template>\n", encoding: "utf8" });
    assert.equal(status, 1, stderr);
    assert.match(stdout, /no-raw-text/, "it did lint");
    assert.deepEqual(readdirSync(join(home, ".nuxt")), ["eslint.config.mjs"]);
  } finally {
    rmSync(home, { recursive: true, force: true });
  }
});
