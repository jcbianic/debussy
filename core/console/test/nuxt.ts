// Stand-ins for the Nuxt auto-imports a composable uses, and the fake gateway behind `$fetch`: what a composable's test (test/composable.ts)
// runs against. Not Nuxt: only what the composables ask of it, kept as near its contract as a test needs. `reset()` between tests.
import { computed, onScopeDispose, reactive, ref, shallowRef, toValue, watch, type MaybeRefOrGetter, type Ref, type WatchSource } from "vue";

/** What @nuxtjs/i18n auto-imports: the real one, which mountComposable (test/composable.ts) has installed (test/i18n.ts). */
export { useI18n } from "vue-i18n";

export interface Call { method: string; path: string; query?: Record<string, unknown>; body?: unknown }
type Answer = unknown | ((call: Call) => unknown);

/** The fake gateway: routes `"METHOD /path"` to an answer (a value, or a function of the call); a thrown error is a failed request. */
export const gateway = {
  routes: new Map<string, Answer>(),
  calls: [] as Call[],
  /** Answers `route` with `answer` from now on. */
  on(route: string, answer: Answer) { this.routes.set(route, answer); },
  /** A gateway error as `$fetch` throws it. */
  failure(statusCode: number, detail: string, code?: string) { return Object.assign(new Error(detail), { statusCode, data: { detail, ...(code ? { code } : {}) } }); },
  /** The calls made to `route` (`"METHOD /path"`), oldest first. */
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
/** ofetch's `create`: the same gateway, which calls the hooks as ofetch does: `onResponse` for any answer, `onResponseError` for an
 *  error status before it throws, `onRequestError` for a request that got no answer at all (an error without a status). */
type Hooks = {
  onResponse?: (ctx: { response: { status: number } }) => unknown;
  onResponseError?: (ctx: { response: { status: number } }) => unknown;
  onRequestError?: (ctx: { error: Error }) => unknown;
};
fetcher.create = (o: Hooks) =>
  async (path: string, opts?: Parameters<typeof fetcher>[1]) => {
    try {
      const out = await fetcher(path, opts);
      await o.onResponse?.({ response: { status: 200 } });
      return out;
    } catch (e) {
      const status = (e as { statusCode?: number }).statusCode;
      if (status === undefined) await o.onRequestError?.({ error: e as Error });
      else { await o.onResponse?.({ response: { status } }); await o.onResponseError?.({ response: { status } }); }
      throw e;
    }
  };
(globalThis as Record<string, unknown>).$fetch = fetcher;

/** The route, where the composables sent the browser, and the data they keep. */
export const nuxt = {
  route: reactive({ path: "/", fullPath: "/", query: {} as Record<string, string | string[]>, hash: "" }),
  navigations: [] as unknown[],
  toasts: [] as { id?: string; color?: string; title: string; description?: string; duration?: number; actions?: { label: string; to?: string; onClick?: () => void }[] }[],
  states: new Map<string, Ref<unknown>>(),
  data: new Map<string, { data: Ref<unknown>; error: Ref<unknown>; reading?: Promise<void>; peers?: Set<() => void> }>(),
  /** The options each key was last read with (`server`, `dedupe`…): what a test asks to see of a read's declaration. */
  options: new Map<string, { server?: boolean; dedupe?: string }>(),
  refreshed: [] as string[][],
  reloads: 0,
  /** What `useRuntimeConfig().app` says: the build this page was loaded from. */
  buildId: "build-1",
  url: "http://127.0.0.1:3000/",
};

export function reset() {
  gateway.routes.clear(); gateway.calls.length = 0;
  Object.assign(nuxt.route, { path: "/", fullPath: "/", query: {}, hash: "" }); nuxt.navigations.length = 0; nuxt.toasts.length = 0; nuxt.states.clear(); nuxt.data.clear(); nuxt.options.clear(); nuxt.refreshed.length = 0; nuxt.reloads = 0; nuxt.buildId = "build-1"; nuxt.url = "http://127.0.0.1:3000/";
}

export const navigateTo = async (to: unknown) => { nuxt.navigations.push(to); };
export const useToast = () => ({ add: (t: (typeof nuxt.toasts)[number]) => { nuxt.toasts.push(t); } });
export const useRoute = () => nuxt.route;
/** The address the console was reached at: its host is what a server's address swaps (ADR 0097 D5). A test sets `nuxt.url`. */
export const useRequestURL = () => new URL(nuxt.url);
export const useRouter = () => ({ replace: async (to: { query: Record<string, string | string[]> }) => { nuxt.route.query = to.query; } });
export function useState<T>(key: string, init: () => T): Ref<T> {
  if (!nuxt.states.has(key)) nuxt.states.set(key, ref(init()) as Ref<unknown>);
  return nuxt.states.get(key) as Ref<T>;
}
/** Nuxt's `refreshNuxtData`: only records the keys asked for. */
export const refreshNuxtData = async (keys: string[]) => { nuxt.refreshed.push(keys); };

/** Nuxt's `reloadNuxtApp`: only counts the reloads asked for. */
export const reloadNuxtApp = async () => { nuxt.reloads += 1; };
export const useRuntimeConfig = () => ({ app: { buildId: nuxt.buildId, baseURL: "/", buildAssetsDir: "/_nuxt/" } });

/** Nuxt's `useAsyncData`: a read under a key, its `data` and `error` shared by whoever reads that key, read again when `watch` or the
 * key changes (a new key, as Nuxt: see below). It reads at once, as on the server, unless `immediate` is false (`status` is then `idle` until the first read); the result is thenable for the first read, and `refresh` never throws. */
export function useAsyncData<T, D = undefined>(
  key: MaybeRefOrGetter<string>, handler: () => Promise<T>,
  o: { watch?: WatchSource[]; default?: () => D; immediate?: boolean; server?: boolean; dedupe?: string } = {},
) {
  nuxt.options.set(toValue(key), { server: o.server, dedupe: o.dedupe });
  const entry = () => {
    const k = toValue(key);
    if (!nuxt.data.has(k)) nuxt.data.set(k, { data: shallowRef(o.default?.()), error: shallowRef(undefined) });
    return nuxt.data.get(k)!;
  };
  const data = shallowRef<T | D | undefined>(entry().data.value as T | D | undefined);
  const error = shallowRef<unknown>(undefined);
  const sync = () => { data.value = entry().data.value as T | D | undefined; error.value = entry().error.value; };
  // Whoever reads the key sees an answer whoever asked for it (the timer of a key is held by one reader, as in Nuxt where `data` is the key's).
  const peers = (entry().peers ??= new Set<() => void>());
  peers.add(sync);
  onScopeDispose(() => peers.delete(sync));
  const status = shallowRef<"idle" | "pending" | "success" | "error">("idle");
  async function refresh() {
    const own = entry();
    status.value = "pending";
    let done!: () => void;
    own.reading = new Promise<void>((r) => { done = r; });   // what another component reading this key at first waits for
    try { own.data.value = await handler(); own.error.value = undefined; status.value = "success"; } catch (e) { own.error.value = e; status.value = "error"; }
    own.reading = undefined;
    done();
    sync();
    for (const peer of own.peers ?? []) peer();
  }
  // As Nuxt does at first, for a read of the browser's (`server: false`): a key being read by another component is not read again by this one.
  const held = entry();
  const first = o.immediate === false ? Promise.resolve() : o.server === false && held.reading ? held.reading.then(sync) : refresh();
  // As Nuxt does, a key that changes is read at once by a reader that read at once at setup, or when the old key held data or was being
  // read; else its read is `idle`.
  watch([...(o.watch ?? []), () => toValue(key)], (now, before) => {
    const [k, old] = [now[now.length - 1], before[before.length - 1]] as string[];
    const was = nuxt.data.get(old!);
    if (k !== old && o.immediate === false && was?.data.value === undefined && !was?.reading) { status.value = "idle"; sync(); return; }
    void refresh();
  });
  return { data, error, status, refresh, then: (f?: (v: undefined) => unknown, r?: (e: unknown) => unknown) => first.then(() => undefined).then(f, r) };
}

/** Nuxt's `useNuxtData`: the data a key holds, read by whoever reads it (a read started elsewhere, by the layout). */
export function useNuxtData<T>(key: string) {
  if (!nuxt.data.has(key)) nuxt.data.set(key, { data: shallowRef(undefined), error: shallowRef(undefined) });
  return { data: computed(() => nuxt.data.get(key)!.data.value as T | undefined) };
}

/** Nuxt's `useCookie`: a value kept for the test, under the cookie's name. */
export function useCookie<T>(name: string, o: { default?: () => T } = {}): Ref<T> {
  return useState(`cookie:${name}`, () => o.default?.() as T);
}
