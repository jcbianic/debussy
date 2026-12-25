// How the server that draws a page reads the gateway (`useGateway`, on the server): it asks the gateway itself. Through the console's own relay (server/api/[...path].ts), each read was a request
// made to itself, with its middlewares, its context and its copy of the answer: 10 to 15 ms of Node a page of eight reads.
type Hook = (ctx: { response?: Response & { _data?: unknown } }) => unknown;
interface Options { headers?: Record<string, string>; onResponse?: Hook | Hook[]; onRequestError?: Hook | Hook[] }

/** ofetch takes a hook or a list: the console's, then the caller's own. */
const hooks = (...all: (Hook | Hook[] | undefined)[]) => all.flat().filter(Boolean);

/** As the relay says it (`isUnreachable`): nothing is there to answer. */
const unreachable: Hook = (ctx) => { ctx.response = new Response(null, { status: 502, statusText: "Bad Gateway" }); };

/** `fetch`, whose `/api/…` is the gateway at `core`, asked for who asked for the page: `asker`, what their request says of them that the gateway reads. It says that
 *  a page is drawn with the answer (`x-debussy-render`): one the gateway gave a moment ago will do, which the page reads again as soon as it lives (`sayingMark`, ADR 0126). Not one
 *  that no read is known to ask (`askedBy`), as after a wait: nothing would be read again, so it is given the present. */
export function readsGateway(fetch: typeof $fetch, core: string, asker: Readonly<Record<string, string>>): typeof $fetch {
  return ((url: string, opts: Options = {}) => fetch(core + url.slice("/api".length), {
    ...opts,
    headers: { ...(asking ? { "x-debussy-render": "1" } : {}), ...asker, ...opts.headers },
    onRequestError: hooks(unreachable, opts.onRequestError),
  } as never)) as typeof $fetch;
}

/** A read a page is drawn with; `past`, once one of its answers was of a moment ago. */
export interface Drawing { past?: boolean }

let asking: Drawing | undefined;   // the read whose requests are leaving

/** What `fetch` gives, its requests known as `read`'s: those it sends at once, not after a wait. */
export function askedBy<T>(read: Drawing, fetch: () => T): T {
  const outer = asking;
  asking = read;
  try { return fetch(); } finally { asking = outer; }
}

/** `fetch`, each of whose answers tells `said` the mark it was read at, "" for one that never came (ofetch asks a second time where a connection was cut: that one tells). One of a moment ago
 *  (`x-debussy-past`) says where the ledger stands now, and is told to the read that asked it (`askedBy`), for the page to read it again. */
export function sayingMark(fetch: typeof $fetch, said: (at: string) => void): typeof $fetch {
  return ((url: string, opts: Options = {}) => {
    const read = asking;
    let at = "";
    return (fetch(url, {
      ...opts,
      onResponse: hooks(({ response }) => {
        const { headers } = response!;
        if (read && headers.has("x-debussy-past")) read.past = true;
        at = headers.get("x-debussy-mark") ?? "";
      }, opts.onResponse),
      onRequestError: hooks(() => { at = ""; }, opts.onRequestError),
    } as never) as Promise<unknown>).finally(() => said(at));
  }) as typeof $fetch;
}
