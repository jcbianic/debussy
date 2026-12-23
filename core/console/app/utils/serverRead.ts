// How the server that draws a page reads the gateway (`useGateway`, on the server): it asks the gateway itself. Through the console's own relay (server/api/[...path].ts), each read was a request
// made to itself, with its middlewares, its context and its copy of the answer: 10 to 15 ms of Node a page of eight reads.
type Hook = (ctx: { response?: Response }) => unknown;
interface Options { headers?: Record<string, string>; onRequestError?: Hook | Hook[] }

/** As the relay says it (`isUnreachable`): nothing is there to answer. */
const unreachable: Hook = (ctx) => { ctx.response = new Response(null, { status: 502, statusText: "Bad Gateway" }); };

/** `fetch`, whose `/api/…` is the gateway at `core`, asked for who asked for the page: `asker`, what their request says of them that the gateway reads. */
export function readsGateway(fetch: typeof $fetch, core: string, asker: Readonly<Record<string, string>>): typeof $fetch {
  return ((url: string, opts: Options = {}) => fetch(core + url.slice("/api".length), {
    ...opts,
    headers: { ...asker, ...opts.headers },
    onRequestError: [unreachable, opts.onRequestError].flat().filter(Boolean),
  } as never)) as typeof $fetch;
}
