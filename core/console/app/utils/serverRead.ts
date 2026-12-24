// How the server that draws a page reads the gateway (`useGateway`, on the server): it asks the gateway itself. Through the console's own relay (server/api/[...path].ts), each read was a request
// made to itself, with its middlewares, its context and its copy of the answer: 10 to 15 ms of Node a page of eight reads.
type Hook = (ctx: { response?: Response & { _data?: unknown } }) => unknown;
interface Options { headers?: Record<string, string>; onResponse?: Hook | Hook[]; onRequestError?: Hook | Hook[] }

/** ofetch takes a hook or a list: the console's, then the caller's own. */
const hooks = (...all: (Hook | Hook[] | undefined)[]) => all.flat().filter(Boolean);

/** As the relay says it (`isUnreachable`): nothing is there to answer. */
const unreachable: Hook = (ctx) => { ctx.response = new Response(null, { status: 502, statusText: "Bad Gateway" }); };

/** `fetch`, whose `/api/…` is the gateway at `core`, asked for who asked for the page: `asker`, what their request says of them that the gateway reads. It says that
 *  a page is drawn with the answer (`x-debussy-render`): one the gateway gave a moment ago will do, of no mark, which the page reads again as soon as it lives (`sayingMark`, ADR 0126). */
export function readsGateway(fetch: typeof $fetch, core: string, asker: Readonly<Record<string, string>>): typeof $fetch {
  return ((url: string, opts: Options = {}) => fetch(core + url.slice("/api".length), {
    ...opts,
    headers: { "x-debussy-render": "1", ...asker, ...opts.headers },
    onRequestError: hooks(unreachable, opts.onRequestError),
  } as never)) as typeof $fetch;
}

const current = new WeakSet<object>();   // the answers read for the render that asked them

/** `fetch`, each of whose answers tells `said` the mark it was read at: "" for one of a moment ago, which says none, and for one that never came. */
export function sayingMark(fetch: typeof $fetch, said: (at: string) => void): typeof $fetch {
  return ((url: string, opts: Options = {}) => fetch(url, {
    ...opts,
    onResponse: hooks(({ response }) => {
      const at = response!.headers.get("x-debussy-mark") ?? "", answer = response!._data;
      if (at && answer instanceof Object) current.add(answer);
      said(at);
    }, opts.onResponse),
    onRequestError: hooks(() => said(""), opts.onRequestError),
  } as never)) as typeof $fetch;
}

/** Whether `answer` was read for the render that asked it, and is what the gateway gave: not one of a moment ago, nor what a read made of several, which does not say. */
export const readNow = (answer: unknown): boolean => current.has(answer as object);
