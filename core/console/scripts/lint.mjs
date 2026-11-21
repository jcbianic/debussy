// `pnpm lint`: ESLint over the console (with its cache) and stylelint over its CSS and its extensions', side by side: neither reads
// the other's files. Each one's report is printed once it ends, ESLint's first; the code is the worse of the two.
import { spawn } from "node:child_process";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const bin = (name) => resolve(ROOT, "node_modules/.bin", name);
const LINTERS = [
  [bin("eslint"), "--max-warnings", "0", "--cache", "--cache-strategy", "content", "--cache-location", "node_modules/.cache/eslint/", "."],
  [bin("stylelint"), "app/assets/css/**/*.css", "e2e/probe/**/*.css", "../../extensions/*/debussy_*/console/**/*.css", "--allow-empty-input"],
];

const run = ([command, ...args]) => new Promise((done) => {
  const child = spawn(command, args, { cwd: ROOT, stdio: ["ignore", "pipe", "pipe"] });
  const out = [];
  child.stdout.on("data", (d) => out.push(d));
  child.stderr.on("data", (d) => out.push(d));
  child.on("error", (e) => out.push(Buffer.from(`${command}: ${e.message}\n`)));
  child.on("close", (code) => done({ code: code ?? 1, out: Buffer.concat(out) }));
});

const ended = await Promise.all(LINTERS.map(run));
for (const { out } of ended) process.stdout.write(out);
process.exitCode = Math.max(...ended.map((e) => e.code));
