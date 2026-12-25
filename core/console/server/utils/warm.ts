// Who draws `/`: this server, or the browser behind the curtain its first byte carries (nuxt.config.ts, `coldCurtain`). The server draws it once it is warm
// (it has drawn a page, so that nobody waits for its modules to load) and while the gateway answers; else the browser is given the curtain at once.
// `server/middleware/warm.ts` asks it for each request.

let warming: Promise<void> | undefined;
let warm = false;

/** Has the server draw a page of its own, once. One that fails has loaded what it draws with all the same. */
export function warmUp(draw: () => Promise<unknown>): Promise<void> {
  return (warming ??= draw().then(() => {}, () => {}).then(() => { warm = true; }));
}

/** Whether this server draws `/` now: it is warm, and the gateway at `coreUrl` answers within `ms`: one that is down refuses at once, one that is busy for longer would hold the page as long. */
export async function drawsHome(coreUrl: string, ms = 1000): Promise<boolean> {
  return warm && fetch(`${coreUrl}/health`, { signal: AbortSignal.timeout(ms) }).then((r) => r.ok, () => false);
}
