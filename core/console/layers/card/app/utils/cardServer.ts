// A card's server (ADR 0097): what the page decides of it, pure. The rules of the process are the Chantier's; here only the address the
// Director opens (the other host than the console's) and how often the page asks again.

/** The address of a server on `port`, the page it opens on `path` (empty: the root), seen from a console served from `hostname`: the other
 * host. On `127.0.0.1` the server opens on `localhost`; on `localhost`, a name, or none known, on `127.0.0.1`: a cookie ignores the port,
 * so a server on the console's own host would be sent the Director's. */
export const cardServerUrl = (hostname: string, port: number, path: string): string =>
  `http://${hostname === "127.0.0.1" ? "localhost" : "127.0.0.1"}:${port}${path}`;

/** Milliseconds between two reads of a server in `state`: 2 s while it starts, 15 s while it runs, none when it is off or failed (the
 * console rests: nothing changes without an act of the Director). */
export const cardServerPeriod = (state: string | undefined): number => (state === "starting" ? 2000 : state === "up" ? 15000 : 0);
