// What a test types for an instance runs in a process of its own, though the one that imported Python's modules is shared.
import { after, test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { cleanEnv } from "./env.mjs";
import { warm } from "./warm.mjs";

const loud = mkdtempSync(join(tmpdir(), "debussy-warm-"));
writeFileSync(join(loud, "sitecustomize.py"), "print('loaded')\n");   // what a module prints as it is imported is taken for no answer
after(() => rmSync(loud, { recursive: true, force: true }));
const { debussy, python } = warm(join(import.meta.dirname, "..", ".."), { ...cleanEnv(process.env), WITNESS: "here", ...(process.platform === "linux" && { PYTHONPATH: loud }) });
const said = ({ status, stdout, stderr }) => ({ status, stdout, stderr });

test("a command answers as `spawnSync` does: its code, what it wrote, the trace of what it raised", () => {
  assert.deepEqual(said(python("import os, sys; print(sys.argv[1:], os.environ['WITNESS']); print('no', file=sys.stderr); sys.exit(3)", "a", "b")),
    { status: 3, stdout: "['a', 'b'] here\n", stderr: "no\n" });
  const raised = python("raise ValueError('no')");
  assert.equal(raised.status, 1);
  assert.match(raised.stderr, /Traceback[\s\S]*ValueError: no\n$/);
  assert.equal(python("import sys; sys.stdout.buffer.write(b'a\\xffb')").stdout, "a\ufffdb");   // what is no text is shown as such
  const asked = debussy("card", "show", "--nope");
  assert.equal(asked.status, 2);
  assert.match(asked.stderr, /No such option/);   // the option's own name is in colours on the CI
});

test("a command leaves nothing to the next one, and what it launches does not read the next one's line", () => {
  assert.equal(python("import builtins, os; os.environ['X'] = builtins.X = '1'; os.chdir('/')").stderr, "");
  assert.equal(python("import builtins, os; print('X' in os.environ, hasattr(builtins, 'X'), os.getcwd() == '/')").stdout, "False False False\n");
  assert.equal(python("import subprocess; print(subprocess.run(['cat'], capture_output=True, timeout=10).stdout)").stdout, "b''\n");
});

// The last test: it kills the process the others share.
test("a command whose shared process is gone says so, and so does the next: none waits for ever", { skip: process.platform !== "linux" }, () => {
  const lost = { status: 1, stdout: "", stderr: "warm.py has ended" };
  assert.deepEqual(python("import os, signal; os.kill(os.getppid(), signal.SIGKILL)"), lost);
  assert.deepEqual(debussy("--help"), lost);
});
