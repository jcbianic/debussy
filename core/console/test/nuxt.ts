// Not Nuxt: only what the composables ask of it, kept as near its contract as a test needs.
import { computed, getCurrentScope, inject, onScopeDispose, reactive, ref, shallowRef, toValue, watch, type ComputedRef, type MaybeRefOrGetter, type Ref, type WatchSource } from "vue";

export { useI18n } from "vue-i18n";

export interface Call { method: string; path: string; query?: Record<string, unknown>; body?: unknown }
type Answer = unknown | ((call: Call) => unknown);

export const gateway = {
  routes: new Map<string, Answer>(),
  calls: [] as Call[],
  mark: "",   // what its answers say of the ledger (`x-debussy-mark`); "": nothing
  on(route: string, answer: Answer) { this.routes.set(route, answer); },
  failure(statusCode: number, detail: string, code?: string) { return Object.assign(new Error(detail), { statusCode, data: { detail, ...(code ? { code } : {}) } }); },
  to(route: string) { return this.calls.filter((c) => `${c.method} ${c.path}` === route); },
};

async function fetcher(path: string, o: { method?: string; query?: Record<string, unknown>; body?: unknown } = {}) {
  const call: Call = { method: o.method ?? "GET", path, query: o.query, body: o.body };
  gateway.calls.push(call);
  const route = `${call.method} ${path}`;
  if (!gateway.routes.has(route)) throw gateway.failure(404, `no route ${route}`);
  const answer = gateway.routes.get(route);
  const out = await (typeof answer === "function" ? (answer as (c: Call) => unknown)(call) : answer);   // an answer may be a promise: one held back, to answer late
  await Promise.resolve();
  return structuredClone(await out);
}
/* Calls the hooks as ofetch does: `onResponse` for any answer, `onResponseError` for an error status before it throws, `onRequestError` for a request that got no answer at all. */
type Hooks = {
  onResponse?: (ctx: { response: { status: number; ok: boolean; headers: Headers }; options: { method: string } }) => unknown;
  onResponseError?: (ctx: { response: { status: number } }) => unknown;
  onRequestError?: (ctx: { error: Error }) => unknown;
};
fetcher.create = (o: Hooks) =>
  async (path: string, opts?: Parameters<typeof fetcher>[1]) => {
    const answered = (status: number) => o.onResponse?.({ response: { status, ok: status < 300, headers: new Headers(gateway.mark ? { "x-debussy-mark": gateway.mark } : {}) }, options: { method: opts?.method ?? "GET" } });
    try {
      const out = await fetcher(path, opts);
      await answered(200);
      return out;
    } catch (e) {
      const status = (e as { statusCode?: number }).statusCode;
      if (status === undefined) await o.onRequestError?.({ error: e as Error });
      else { await answered(status); await o.onResponseError?.({ response: { status } }); }
      throw e;
    }
  };
(globalThis as Record<string, unknown>).$fetch = fetcher;

export const nuxt = {
  hydrating: false,
  drawn: true,   // by the server: false of a cold start's page, which Nuxt says `hydrating` all the same
  route: reactive({ path: "/", fullPath: "/", query: {} as Record<string, string | string[]>, hash: "", meta: {} as { reads?: () => { key: string }[] } }),
  navigations: [] as unknown[],
  /** What the router does of a navigation, when a test needs it: the route a region is given follows. */
  onNavigate: undefined as ((to: unknown, options?: unknown) => unknown) | undefined,
  toasts: [] as { id?: string; open?: boolean; icon?: string; color?: string; title: string; description?: string; duration?: number; actions?: { label: string; to?: string; onClick?: () => void }[] }[],
  states: new Map<string, Ref<unknown>>(),
  data: new Map<string, { data: Ref<unknown>; error: Ref<unknown>; reading?: Promise<void>; peers?: Map<() => void, () => Promise<void>> }>(),
  /** The options each key was last read with (`server`, `lazy`, `dedupe`…): what a test asks to see of a read's declaration. */
  options: new Map<string, { server?: boolean; lazy?: boolean; dedupe?: string }>(),
  refreshed: [] as string[][],
  /** The keys `useNuxtData` was asked outside any scope (in a computed's getter): Nuxt counts such a reader for good, so the key is never let go. */
  held: [] as string[],
  /** A tab that keeps its answers (`readRule`, useRead.ts): a new reader of a key already answered draws it, its first read over at once, and reads it again behind. */
  kept: false,
  reloads: 0,
  buildId: "build-1",
  url: "http://127.0.0.1:3000/",
};

export function reset() {
  gateway.routes.clear(); gateway.calls.length = 0; gateway.mark = "";
  Object.assign(nuxt.route, { path: "/", fullPath: "/", query: {}, hash: "", meta: {} }); nuxt.navigations.length = 0; nuxt.onNavigate = undefined; nuxt.toasts.length = 0; nuxt.states.clear(); nuxt.data.clear(); nuxt.options.clear(); nuxt.refreshed.length = 0; nuxt.held.length = 0; nuxt.kept = false; nuxt.reloads = 0; nuxt.hydrating = false; nuxt.drawn = true; nuxt.buildId = "build-1"; nuxt.url = "http://127.0.0.1:3000/";
}

export const navigateTo = async (to: unknown, options?: unknown) => { nuxt.navigations.push(to); await nuxt.onNavigate?.(to, options); };
/* As Nuxt UI's: `add` gives the toast its id; `remove` closes it, and a test still reads it, `open` false. */
export const useToast = () => ({
  add: (t: (typeof nuxt.toasts)[number]) => { t.id ??= `toast-${nuxt.toasts.length}`; nuxt.toasts.push(t); return t; },
  remove: (id: string) => { for (const t of nuxt.toasts) if (t.id === id) t.open = false; },
});
/* As Nuxt UI's, for what the UFormField of the stubs gives: the id its label points to. */
export const useFormField = () => ({ id: inject<ComputedRef<string> | undefined>("form-field", undefined), ariaAttrs: ref({}) });
export const useRoute = () => nuxt.route;
/** What a page does before it lives is in the server's HTML: the e2e prove it. */
export const onPrehydrate = (_act: (el: HTMLElement) => void) => undefined;
/** Of Nuxt's app, whether the page hydrates (a test sets `nuxt.hydrating`), whether the server drew it, the reads its readers hold (how many, and what reads again), and the answers of its payload, by key, which a read asked ahead adds to (`readAhead`). */
export const useNuxtApp = () => ({ isHydrating: nuxt.hydrating, _asyncData: new Proxy({} as Record<string, { _deps: number; execute: () => Promise<void> } | undefined>, { get: (_, key) => { const [first, ...others] = nuxt.data.get(String(key))?.peers?.values() ?? []; return first && { _deps: 1 + others.length, execute: first }; } }), payload: { serverRendered: nuxt.drawn, _errors: {}, data: new Proxy({} as Record<string, unknown>, {
  get: (_, key) => (typeof key === "string" ? answered(key).data.value : undefined), set: (_, key, answer) => { answered(String(key)).data.value = answer; return true; },
}) } });
const answered = (key: string) => {
  if (!nuxt.data.has(key)) nuxt.data.set(key, { data: shallowRef(undefined), error: shallowRef(undefined) });
  return nuxt.data.get(key)!;
};
/* Its host is what a server's address swaps (ADR 0097 D5). A test sets `nuxt.url`. */
export const useRequestURL = () => new URL(nuxt.url);
export const useRouter = () => ({ currentRoute: { get value() { return nuxt.route; } }, getRoutes: () => [], replace: async (to: { query: Record<string, string | string[]> }) => { nuxt.route.query = to.query; } });
export function useState<T>(key: string, init: () => T): Ref<T> {
  if (!nuxt.states.has(key)) nuxt.states.set(key, ref(init()) as Ref<unknown>);
  return nuxt.states.get(key) as Ref<T>;
}
export const refreshNuxtData = async (keys: string[]) => { nuxt.refreshed.push(keys); };

export const reloadNuxtApp = async () => { nuxt.reloads += 1; };
export const useRuntimeConfig = () => ({ app: { buildId: nuxt.buildId, baseURL: "/", buildAssetsDir: "/_nuxt/" } });

/** Nuxt's `useAsyncData`: a read under a key, its `data` and `error` shared by whoever reads that key, read again when `watch` or the
 * key changes (a new key, as Nuxt: see below). It reads at once, as on the server, unless `immediate` is false (`status` is then `idle` until the first read); the result is thenable for the first read, and `refresh` never throws. */
export function useAsyncData<T, D = undefined>(
  key: MaybeRefOrGetter<string>, handler: () => Promise<T>,
  o: { watch?: WatchSource[]; default?: () => D; immediate?: boolean; server?: boolean; lazy?: boolean; dedupe?: string } = {},
) {
  nuxt.options.set(toValue(key), { server: o.server, lazy: o.lazy, dedupe: o.dedupe });
  const entry = () => {
    const k = toValue(key);
    if (!nuxt.data.has(k)) nuxt.data.set(k, { data: shallowRef(o.default?.()), error: shallowRef(undefined) });
    return nuxt.data.get(k)!;
  };
  const data = shallowRef<T | D | undefined>(entry().data.value as T | D | undefined);
  const error = shallowRef<unknown>(undefined);
  const sync = () => { data.value = entry().data.value as T | D | undefined; error.value = entry().error.value; };
  // Whoever reads the key sees an answer whoever asked for it (the timer of a key is held by one reader, as in Nuxt where `data` is the key's).
  const shared = !!entry().peers?.size;
  const join = () => { const peers = (entry().peers ??= new Map()); peers.set(sync, refresh); return peers; };
  let peers = join();
  onScopeDispose(() => peers.delete(sync));
  const status = shallowRef<"idle" | "pending" | "success" | "error">("idle");
  async function refresh(ask: { dedupe?: string } = {}) {
    const own = entry();
    if (ask.dedupe === "defer" && own.reading) { await own.reading; sync(); return; }   // the read under way is joined, never asked again
    status.value = "pending";
    let done!: () => void;
    const reading = own.reading = new Promise<void>((r) => { done = r; });   // what another component reading this key at first waits for
    let answer: { data: T } | { error: unknown };
    try { answer = { data: await handler() }; } catch (error) { answer = { error }; }
    if (own.reading !== reading) { await own.reading; done(); sync(); return; }   // asked again meanwhile: Nuxt drops this answer, and the newest is waited for
    if ("data" in answer) { own.data.value = answer.data; own.error.value = undefined; status.value = "success"; } else { own.error.value = answer.error; status.value = "error"; }
    own.reading = undefined;
    done();
    sync();
    for (const peer of own.peers?.keys() ?? []) peer();
  }
  // As Nuxt does at first (`dedupe: "defer"`), and for a read of the browser's (`server: false`): a key being read by another component is not read again by this one.
  const held = entry();
  const drawn = nuxt.hydrating && nuxt.drawn && held.data.value !== undefined;   // the payload says it: a page that hydrates reads nothing of what its server drew
  const seen = !drawn && nuxt.kept && o.immediate !== false && held.data.value !== undefined;
  const answered = shared && !o.lazy && held.data.value !== undefined && !held.reading;   // by another reader's read, that component still there: Nuxt asks nothing for one more, but a lazy one
  if (drawn || seen || answered) status.value = "success";
  if (seen && !answered) queueMicrotask(() => void refresh());
  const first = o.immediate === false || drawn || seen || answered ? Promise.resolve() : (o.server === false || o.dedupe === "defer") && held.reading ? held.reading.then(() => { sync(); status.value = held.error.value === undefined ? "success" : "error"; }) : refresh();
  // As Nuxt does, a key that changes is read at once by a reader that read at once at setup, or when the old key held data or was being
  // read; else its read is `idle`.
  watch([...(o.watch ?? []), () => toValue(key)], (now, before) => {
    const [k, old] = [now[now.length - 1], before[before.length - 1]] as string[];
    const was = nuxt.data.get(old!);
    if (k !== old) { peers.delete(sync); peers = join(); }   // its reader is the new key's from now on
    if (k !== old && o.immediate === false && was?.data.value === undefined && !was?.reading) { status.value = "idle"; sync(); return; }
    void refresh();
  });
  return { data, error, status, refresh, execute: refresh, then: (f?: (v: undefined) => unknown, r?: (e: unknown) => unknown) => first.then(() => undefined).then(f, r) };
}

export function useNuxtData<T>(key: string) {
  answered(key);
  if (!getCurrentScope()) nuxt.held.push(key);
  return { data: computed(() => answered(key).data.value as T | undefined) };
}

export function useCookie<T>(name: string, o: { default?: () => T } = {}): Ref<T> {
  return useState(`cookie:${name}`, () => o.default?.() as T);
}
