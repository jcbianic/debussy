// `node scripts/preview.mjs --console-port <port>`: the console of this branch, on a throwaway instance (the recipe `apercu` of a board's card).
// The instance is `e2e/instance.mjs`'s: empty, with the fake `claude`, `gh` and `vibe`; it is removed when this script is killed.
import { pathToFileURL } from "node:url";
import { onKilled } from "../e2e/env.mjs";
import { throwaway } from "../e2e/instance.mjs";

const USAGE = "usage: node scripts/preview.mjs --console-port <port>";

/** The console's port, from `--console-port <port>`. */
export function previewPort(argv) {
  const at = argv.indexOf("--console-port");
  const port = at < 0 ? NaN : Number(argv[at + 1]);
  if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error(USAGE);
  return port;
}

async function main() {
  const port = previewPort(process.argv.slice(2));
  let instance;
  onKilled(() => instance?.stop());
  instance = await throwaway({ consolePort: port });
  const status = await instance.exited;   // `debussy start` ended on its own
  await instance.stop();
  process.exit(status);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch((e) => { console.error(e.message); process.exit(2); });
}
