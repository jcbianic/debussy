#!/usr/bin/env node
// Is this file a scene? The console's own check (sceneOr), then the core's grammar (the Python module that serves an instance's scene): both must pass.
//   node check.mjs scenes/current.svg.txt
import { readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { resolve } from "node:path";
const C = "/home/user/debussy/core";
const { sceneOr } = await import(`${C}/console/app/utils/curtain.ts`);
const file = process.argv[2], text = readFileSync(file, "utf8");
const lines = text.split("\n").filter(Boolean);
const mods = lines.map((l) => (l.match(/class="([^"]*)"/)?.[1] ?? "").split(" ").slice(1).map((m) => m.replace("curtain__layer--", "")).join("+") || "still");
const report = { file, bytes: Buffer.byteLength(text), kib: +(Buffer.byteLength(text) / 1024).toFixed(1), layers: lines.length, paths: (text.match(/<path /g) ?? []).length, modifiers: mods, consoleCheck: sceneOr(text) === text ? "ok" : "REFUSED by sceneOr (or not byte-identical after it)" };
try {
  const py = "import sys\nfrom debussy.instance.curtain import read\nt=open(sys.argv[1]).read()\ns=read(t)\nprint('ok' if s.text==t else 'ok but rewritten differently', s.layers, s.bytes)";
  report.coreCheck = execFileSync("uv", ["run", "--quiet", "python", "-c", py, resolve(file)], { cwd: C, encoding: "utf8" }).trim();
} catch (e) { report.coreCheck = "REFUSED: " + String(e.stderr || e.message).trim().split("\n").slice(-1)[0]; }
report.budget = `${report.layers}/32 layers, ${report.kib}/512 KiB`;
console.log(JSON.stringify(report, null, 1));
process.exit(report.consoleCheck === "ok" && report.coreCheck.startsWith("ok") ? 0 : 1);
