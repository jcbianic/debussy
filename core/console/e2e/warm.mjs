import { spawn, spawnSync } from "node:child_process";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { MessageChannel, Worker, isMainThread, receiveMessageOnPort, workerData } from "node:worker_threads";

/** What a test types for an instance, whose environment is `env`: `debussy(...argv)`, and `python(code, ...argv)` on the domain. Each answers as `spawnSync` does, `{ status, stdout, stderr }`, once the command has ended.
 *  A command takes 0.7 s of a processor to import Python's modules, and a tenth of that to do what it is asked: here one process has imported them, and forks for each command (warm.py). A fork of a process is not safe on macOS: there, each command starts its own. */
export function warm(core, env) {
  if (process.platform !== "linux") {
    const run = (...argv) => spawnSync("uv", ["run", ...argv], { cwd: core, env, encoding: "utf8" });
    return { debussy: (...argv) => run("debussy", ...argv), python: (code, ...argv) => run("python", "-c", code, ...argv) };
  }
  const { port1: port, port2 } = new MessageChannel();
  const told = new Int32Array(new SharedArrayBuffer(4));
  new Worker(new URL(import.meta.url), { workerData: { core, env, port: port2, told }, transferList: [port2] }).unref();
  const ask = (asked) => {
    port.postMessage(asked);
    Atomics.wait(told, 0, 0);
    Atomics.store(told, 0, 0);
    return receiveMessageOnPort(port).message;
  };
  return { debussy: (...argv) => ask({ argv }), python: (code, ...argv) => ask({ code, argv }) };
}

// The thread that speaks to that process while the test's own waits, as it would in `spawnSync`.
if (!isMainThread) {
  const { core, env, port, told } = workerData;
  const answer = (said) => { port.postMessage(said); Atomics.store(told, 0, 1); Atomics.notify(told, 0); };
  const python = spawn("uv", ["run", "python", join(import.meta.dirname, "warm.py")], { cwd: core, env, stdio: ["pipe", "pipe", "inherit"] });
  let waiting = false, over = false;
  const ended = () => answer({ status: 1, stdout: "", stderr: "warm.py has ended" });   // said, never waited for
  for (const end of ["error", "exit"]) python.once(end, () => { over = true; if (waiting) ended(); waiting = false; });
  python.stdin.on("error", () => {});
  createInterface({ input: python.stdout }).on("line", (line) => {
    let said;
    try { said = JSON.parse(line); } catch { return console.error(line); }   // no answer: a module printed it as it was imported
    waiting = false;
    answer(said);
  });
  port.on("message", (asked) => { if (over) return ended(); waiting = true; python.stdin.write(`${JSON.stringify(asked)}\n`); });
}
