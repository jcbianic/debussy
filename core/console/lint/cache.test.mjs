// A check spared by mistake would let an error through: whatever it reads must run it again.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, renameSync, rmSync, symlinkSync, utimesSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { digest, unlessDone } from "./cache.mjs";

/* A folder of three files and one beside it, checked once, green; `again` says whether the check runs now. */
async function checked(t) {
  const top = mkdtempSync(join(tmpdir(), "debussy-cache-")), root = join(top, "[console]");
  const exitCode = process.exitCode;
  t.after(() => { rmSync(top, { recursive: true }); process.exitCode = exitCode; });
  t.mock.method(console, "log", () => {});
  const write = (file, text) => { mkdirSync(join(root, file, ".."), { recursive: true }); writeFileSync(join(root, file), text); };
  for (const file of ["app/a.ts", "app/b.ts", ".nuxt/types.d.ts", "../domain/a.py"]) write(file, file);
  const again = async (verdict = () => true) => {
    let ran = false;
    await unlessDone("check", { folders: ["."], sources: ["../domain/*.py"], made: [".nuxt/**/*"], root }, () => { ran = true; return verdict(); });
    return ran;
  };
  assert.equal(await again(), true, "the first time");
  assert.equal(await again(), false, "on the same files");
  return { root, write, again };
}

test("a file written anew with the same text spares the check; what is installed or built is not read", async (t) => {
  const { write, again } = await checked(t);
  write("app/a.ts", "app/a.ts");
  write("node_modules/x/index.js", "1");
  write(".output/server.js", "1");
  assert.equal(await again(), false);
});

test("a file changed, added, renamed or removed runs it again, whatever its date says", async (t) => {
  const { root, write, again } = await checked(t);
  const old = (file) => utimesSync(join(root, file), 0, 0);
  for (const change of [
    () => { write("app/a.ts", "changed"); old("app/a.ts"); },
    () => { write("app/c.ts", "added"); old("app/c.ts"); },
    () => renameSync(join(root, "app/c.ts"), join(root, "app/d.ts")),
    () => rmSync(join(root, "app/d.ts")),
    () => write("app/.e/.f.ts", "a dotfile"),
    () => write("app/.e/.f.ts", "changed"),
    () => write("../domain/a.py", "changed"),
    () => write(".nuxt/types.d.ts", "written by another command"),
  ]) {
    change();
    assert.equal(await again(), true, String(change));
    assert.equal(await again(), false, String(change));
  }
});

test("a check that failed runs again, and so does one whose files moved while it ran", async (t) => {
  const { write, again } = await checked(t);
  write("app/a.ts", "wrong");
  assert.equal(await again(() => false), true);
  assert.equal(process.exitCode, 1);
  assert.equal(await again(() => false), true, "the same files, still wrong");
  assert.equal(await again(() => { write("app/b.ts", "edited under it"); return true; }), true);
  write("app/b.ts", "app/b.ts");   // as it was when the check began
  assert.equal(await again(), true, "what it read of the file is not known");
  assert.equal(await again(), false);
});

test("a link to a folder, or to nothing, leaves what the check reads unknown: it runs each time, and stops nothing", async (t) => {
  const { root, again } = await checked(t);
  for (const target of ["../.nuxt", "nowhere"]) {
    symlinkSync(target, join(root, "app/link"));
    assert.equal(await again(), true, target);
    assert.equal(await again(), true, target);
    rmSync(join(root, "app/link"));
    assert.equal(await again(), false, "without it, the files are those it last passed on");
  }
});

test("a digest tells apart files and values that say the same end to end", () => {
  assert.notEqual(digest("ab", "c"), digest("a", "bc"));
  assert.equal(digest("ab", "c"), digest("ab", "c"));
});
