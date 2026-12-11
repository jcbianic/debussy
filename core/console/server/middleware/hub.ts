// Before every route: the console answers only to the `Host` and the `Origin` the hub listens as (ADR 0107, `server/utils/hub.ts`).
// A call the console makes to itself (its server rendering, `localFetch`) has no peer on a socket and carries no browser's `Host`: it is
// not a request of the network, and passes.
import { AT_HUB, atHub, hostsOf, judge } from "../utils/hub";

export default defineEventHandler((event) => {
  const socket = event.node.req.socket;
  if (!socket?.remoteAddress) return;
  // The fact "the browser is at the hub" is the console's alone to say: what a browser sends under this name is overwritten.
  event.node.req.headers[AT_HUB] = atHub(socket.remoteAddress, socket.localAddress) ? "1" : "0";
  const verdict = judge(
    { host: getRequestHeader(event, "host"), origin: getRequestHeader(event, "origin"), path: event.path },
    hostsOf(process.env.DEBUSSY_CONSOLE_HOSTS),
  );
  if (!verdict.ok) throw createError({ statusCode: 403, statusMessage: verdict.why });
});
