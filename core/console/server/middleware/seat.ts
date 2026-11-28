// Before every route: the console answers only to the `Host` and the `Origin` the seat listens as (ADR 0102, `server/utils/seat.ts`).
// A call the console makes to itself (its server rendering, `localFetch`) has no peer on a socket and carries no browser's `Host`: it is
// not a request of the network, and passes.
import { hostsOf, judge } from "../utils/seat";

export default defineEventHandler((event) => {
  if (!event.node.req.socket?.remoteAddress) return;
  const verdict = judge(
    { host: getRequestHeader(event, "host"), origin: getRequestHeader(event, "origin"), path: event.path },
    hostsOf(process.env.DEBUSSY_CONSOLE_HOSTS),
  );
  if (!verdict.ok) throw createError({ statusCode: 403, statusMessage: verdict.why });
});
