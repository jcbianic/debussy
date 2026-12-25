// A read of the gateway under a key: Nuxt's `useAsyncData`, with the console's rules of a read, `readRule`. Every read of the console goes
// through here (usePolledRead too), never through `useAsyncData` itself (ESLint, `debussy/one-read`).
//
// What the server draws must be what its payload says, or the browser hydrates onto other text (« Hydration completed but contains
// mismatches »). Nuxt reads a key again on the server each time a component asks for it once the first read has answered: the layout
// draws its header with the first answer, a page that asks the same key afterwards (the upkeep, the instance, the steward) writes a
// second into the payload, and when the gateway moved in between (a run that ended, a restart) the header hydrates onto other text.
//
// A page is as quick as its reads begin early: those its meta declares (`reads`) are asked before it is set up (`readAhead`), and the page
// that arrives finds them under way or answered.
import type { AsyncDataOptions, NuxtApp } from "#app";
import type { Ref } from "vue";

type Cause = "initial" | "refresh:hook" | "refresh:manual" | "watch";

/** A read written once, for the composable that holds its key and for the page that asks it ahead (`readAhead`). Its `key` says all that `fetch`
 *  asks: what one asked under it, the other draws. `outside`: it reads neither the ledger nor a file its mark stamps, so nothing says it moved. */
export interface ConsoleRead<T = unknown> { key: string; fetch: () => Promise<T>; outside?: boolean }

/** A read written once, as useRead and usePolledRead take it: its key and what it asks, those it has now for one that changes. */
export const readOf = <T>(read: ConsoleRead<T> | (() => ConsoleRead<T>)): readonly [MaybeRefOrGetter<string>, () => Promise<T>] =>
  (typeof read === "function" ? [() => read().key, () => read().fetch()] : [read.key, read.fetch]);

/** Whether the page hydrates onto what the server drew. Nuxt says `isHydrating` of a page no server drew too (a cold start, server/utils/warm.ts): that one draws nothing before it has read. */
export const hydrates = (app: Pick<NuxtApp, "isHydrating" | "payload">) => !!app.isHydrating && !!app.payload.serverRendered;

/** How many answers the tab keeps of the keys no reader holds any longer: a page holds twenty to forty keys, so the last page or two. Those asked
 *  ahead of a page nobody opened are counted apart, half as many: a pointer that goes down a list never pushes out the page it came from. */
const KEPT = 64;

/** How old an answer may be and still be the arrival's own: from the link pointed at, or pressed, to the page set up. */
const ARRIVAL_MS = 2_000;

/** What a read asked, when, and what the ledger's feed said then: its mark, the tab's acts. */
interface Asked { key: string; at: number; mark: string; acts: number }
/** A read under way; `ahead`, its answer to come, when it was asked before its reader was there; `none`: the gateway answered that there is nothing there; `past`, at the server, that what it gave is of a moment ago. */
interface Begun extends Drawing { asked: Asked; ahead?: Promise<unknown>; none?: boolean }

/** What every read asks of Nuxt: its cached data (`cached`), what a key asked again while its read is under way does (`dedupe`), and what a key
 *  no reader holds any longer loses (`left`). On the server a key asked again joins the read under way (`defer`): the shell asks one key from
 *  several composables (the boards from four), and Nuxt's own `cancel` would drop the read under way and send it again for each, so that a page's
 *  render read each such key two to four times and waited for the last. In the browser the newest ask wins (`cancel`): a watch, or the refresh after
 *  an act, supersedes a read under way, whose answer may say the state before the act. But a reader's first ask joins it (`first`), for
 *  the same reason as at the server, unless that read began before the tab's last act. */
export function readRule(server: boolean = import.meta.server, kept: number = KEPT, feed: LedgerFeed = LEDGER, now: () => number = () => Date.now()) {
  const gone = new Map<string, { acts: number; read: boolean }>();   // the keys no reader holds, whose answers the tab keeps, with the acts made when each was left and whether a reader ever held it: the oldest left first
  const under = new WeakMap<NuxtApp, Map<string, Begun>>();   // the reads under way: a server has an app a request
  const declared = new Map<string, boolean>();   // the keys the pages declare, and whether the ledger's mark says that what they read moved
  const asks = new WeakMap<object, Asked>();   // how the browser asked each answer of theirs: by the answer, since a read may be superseded and its answer never held
  const last = new Map<string, Asked>();   // how what each key's readers draw was asked
  const acted = new Map<string, number>();   // the tab's acts when what each key's readers draw was asked: none of what the server drew
  const anew = new Set<string>();   // the keys read again once the page is there (`redrawn`), and not answered yet
  const before = new WeakMap<NuxtApp, string[]>();   // at the server, the keys whose answer is of a moment ago (`sayingMark`)
  const without = new WeakMap<NuxtApp, Set<string>>();   // at the server, the keys whose answer this render did not wait for (`soon`)
  const told = new WeakMap<NuxtApp, Map<string, Promise<unknown>>>();   // at the server, the reads whose key another read told (`later`), by that key
  let unnamed = 0;
  const underWay = (app: NuxtApp) => under.get(app) ?? under.set(app, new Map()).get(app)!;
  const past = (app: NuxtApp) => before.get(app) ?? before.set(app, []).get(app)!;
  const forgone = (app: NuxtApp) => without.get(app) ?? without.set(app, new Set()).get(app)!;
  /** `key` is drawn without its answer: the payload says nothing of it, not even its reader's default, which Nuxt would take for an answer, and the browser reads it as it mounts. */
  const forgo = (app: NuxtApp, key: string) => { forgone(app).add(key); app.hook("app:rendered", () => { Reflect.deleteProperty(app.payload.data, key); }); };
  /** The read of `key` one who asks it now joins: under way since the tab's last act or, for the arrival it was asked for and while the ledger stands,
   *  answered that there is nothing there. */
  const joined = (app: NuxtApp, key: string) => {
    const begun = underWay(app).get(key);
    return begun?.asked.acts === feed.acts && (!begun.none || (begun.asked.mark === feed.mark && now() - begun.asked.at < ARRIVAL_MS)) ? begun : undefined;
  };
  const askedNow = (key: string): Asked => ({ key, at: now(), mark: feed.mark, acts: feed.acts });
  const noting = <T>(answer: T, asked: Asked): T => { if (declared.has(asked.key) && Object(answer) === answer) asks.set(answer as object, asked); return answer; };
  /** How `answer` was asked under `key` since the tab's last act: nothing for one the server asked, nor for one another key gave (`keepSame`). */
  const askOf = (key: string, answer: unknown) => { const asked = asks.get(answer as object); return asked?.key === key && asked.acts === feed.acts ? asked : undefined; };
  const young = (key: string, answer: unknown, ms = ARRIVAL_MS) => now() - (askOf(key, answer)?.at ?? -Infinity) < ms;
  /** Whether a read of `key` would say `answer` again: the ledger's mark did not move since it was asked, nor too long a time, by which a view also
   *  judges (a card late): that of an open page while nothing moves. Of a read outside the ledger, or while no mark is said, only the arrival's own holds. */
  const holds = (key: string, answer: unknown) => {
    if (!feed.live || !declared.get(key)) return young(key, answer);
    return askOf(key, answer)?.mark === feed.mark && young(key, answer, LEDGER_QUIET_MS);
  };
  /** An answer kept from before the tab's last act says the state the act changed: a page seen again after it is read before it is drawn (the card
   *  archived must not show on its board for a moment). */
  const stale = (key: string) => (gone.get(key)?.acts ?? feed.acts) < feed.acts;
  const again = (app: NuxtApp, key: string) => { const read = app._asyncData[key]; if (read?._deps) void read.execute(); };
  /** The answer of a key no reader holds is kept among the last `kept`, or the last half as many of those no reader ever held (`read`); beyond, the
   *  oldest are forgotten, but one read again meanwhile. */
  const keep = (app: NuxtApp, key: string, acts: number, read = gone.get(key)?.read ?? false) => {
    gone.delete(key);
    gone.set(key, { acts, read });
    const kin = [...gone.keys()].filter((k) => gone.get(k)!.read === read);
    for (const old of kin.slice(0, Math.max(0, kin.length - (read ? kept : Math.ceil(kept / 2))))) {
      gone.delete(old);
      if (app._asyncData[old]) continue;
      declared.delete(old);
      for (const answers of [app.payload.data, app.payload._errors]) Reflect.deleteProperty(answers, old);
    }
  };
  return {
    /** A reader's `getCachedData`: on the server, a key already read in this request answers what it answered (one request, one answer per key, whoever
     *  asks); in the browser, the payload while it hydrates, then, to a new reader that reads at once, the key's last answer if the tab kept it and
     *  that read did not fail: a page seen again draws at once, and the key is read again behind it, whose answer wins, a failure included, unless a read
     *  would say the same (`holds`) and the reader reads on (`polled`): nothing would correct what another draws, for its whole visit, where the mark was
     *  not said yet or says nothing (a skill's folder). A `fresh` reader (useRead) draws none older than its arrival but one that holds; a refresh reads. */
    cached: (o: { immediate?: boolean; fresh?: boolean; polled?: boolean } = {}) => (key: string, app: NuxtApp, ctx: { cause: Cause }): unknown => {
      const answer = app.payload.data[key];
      if (app.isHydrating || (server && ctx.cause === "initial")) return answer;
      if (ctx.cause === "initial" && o.immediate !== false && answer !== undefined && !app.payload._errors[key]) {
        const held = holds(key, answer);
        acted.set(key, feed.acts);
        if (held && (o.polled || young(key, answer))) { last.set(key, askOf(key, answer)!); return answer; }
        if (held || (o.fresh ? young(key, answer) : !stale(key))) { queueMicrotask(() => again(app, key)); return answer; }   // once Nuxt holds the key's read
      }
      return ctx.cause === "refresh:manual" || ctx.cause === "refresh:hook" ? undefined : app.static.data[key];
    },
    dedupe: server ? ("defer" as const) : ("cancel" as const),
    /** What a reader's first ask of `key` does while a read of it is under way. */
    first: (app: NuxtApp, key: string) => (server || !underWay(app).has(key) || joined(app, key) ? ("defer" as const) : ("cancel" as const)),
    /** Asks a read before its reader is there: not of a key another holds, nor one under way since the tab's last act, nor one whose answer still
     *  holds. At the server its answer waits for the reader, and is nothing to the request until then; in the browser it is kept as the answer of a key
     *  left. A failure is forgotten, and the page asks again; that there is nothing there (404) is an answer, which the page says at once. */
    ahead(app: NuxtApp, { key, fetch, outside }: ConsoleRead) {
      if (!server && hydrates(app)) return;   // an answer the server did not give is not the page's to hydrate on
      if (!server) declared.set(key, !outside);
      const reads = underWay(app);
      if (app._asyncData[key]?._deps || joined(app, key) || holds(key, app.payload.data[key])) return;
      const mine: Begun = { asked: askedNow(key) };
      mine.ahead = askedBy(mine, fetch);
      reads.set(key, mine);
      const ended = (answer?: unknown) => {
        if (server || reads.get(key) !== mine) return;   // its reader took it, or it was asked again
        reads.delete(key);
        if (answer === undefined || app._asyncData[key]?._deps) return;
        app.payload.data[key] = noting(answer, mine.asked);
        Reflect.deleteProperty(app.payload._errors, key);
        keep(app, key, mine.asked.acts);
      };
      mine.ahead.then(ended, (failure: unknown) => { mine.none = isNotFound(failure); if (!mine.none) ended(); });
    },
    /** The keys a render draws on what the gateway answered a moment ago (ADR 0126): a list that grows as they answer. */
    past,
    /** Reads again each of `keys` a reader holds: those the server drew the page with so (`past`). What says the same is left as it is: an editor drawn with it,
     *  where the reader already writes, is not filled again. */
    redrawn(app: NuxtApp, keys: readonly string[]) { for (const key of keys) if (app._asyncData[key]?._deps) { anew.add(key); again(app, key); } },
    /** At the server, which follows no key that changes, a read whose key another one tells (`after`): asked once that one has answered, one read a key whoever asks, under
     *  a name of its own until the page is drawn. What it read takes its key then: the browser, which knows it at once, looks for it there. */
    later<T>(app: NuxtApp, after: Promise<unknown>, key: () => string, ask: () => Promise<T>): [name: string, ask: () => Promise<T>] {
      const name = `later:${++unnamed}`, asked = told.get(app) ?? told.set(app, new Map()).get(app)!;
      app.hook("app:rendered", () => {
        for (const answers of [app.payload.data, app.payload._errors]) {
          if (answers[name] !== undefined && !forgone(app).has(key())) answers[key()] ??= answers[name];
          Reflect.deleteProperty(answers, name);
        }
      });
      return [name, () => after.then(() => {
        const k = key(), read = asked.get(k) ?? (app.payload.data[k] === undefined ? ask() : Promise.resolve(app.payload.data[k]));
        asked.set(k, read);
        return read as Promise<T>;
      })];
    },
    /** The read of `key` for its reader, noted as under way until it ends: the one asked ahead, if the tab did nothing since, or else `fetch`. `make`:
     *  what the reader makes of the answer. One the server did not wait for is not asked again in this render: whoever draws it, the header or the page, does so without it, on its default (`none`). */
    noted<T>(app: NuxtApp, key: string, fetch: () => Promise<T>, make: (answer: T) => T = (answer) => (anew.has(key) ? keepSame(app.payload.data[key], answer) : answer), none: () => T = () => undefined as T): Promise<T> {
      if (forgone(app).has(key)) return Promise.resolve(none());
      const reads = underWay(app), begun = joined(app, key), sooner = begun?.ahead && begun;
      const mine: Begun = { asked: sooner ? sooner.asked : askedNow(key) };
      reads.set(key, mine);
      if (!server) last.set(key, mine.asked);
      const moved = declared.get(key) && mine.asked.mark !== feed.mark;   // since it was asked ahead: its reader was not there to hear it
      return ((sooner ? sooner.ahead : askedBy(mine, fetch)) as Promise<T>).then((answer) => {
        if (server && answer === undefined) { forgo(app, key); return none(); }
        if ((sooner || mine).past) past(app).push(key);
        if (!server) acted.set(key, mine.asked.acts);
        if (moved) setTimeout(() => { if (!reads.has(key)) again(app, key); }, 0);   // once Nuxt holds the answer
        return noting(make(answer), mine.asked);
      }).finally(() => { anew.delete(key); if (reads.get(key) === mine) reads.delete(key); });
    },
    /** Whether `key` was just asked, since the tab's last act and at the mark still said: what that act wakes would read it again for the same answer. */
    followed: (key: string) => { const asked = last.get(key); return feed.live && !!asked && asked.acts === feed.acts && asked.mark === feed.mark && now() - asked.at < ARRIVAL_MS; },
    /** Whether what the readers of `key` draw was asked before the tab's last act, whose change it does not say: a read held at rest by the layout (`during`) hears no act. */
    outdated: (key: string) => (acted.get(key) ?? 0) < feed.acts,
    /** How long ago what the readers of `key` draw was asked: nothing for what the server drew. */
    age: (key: string) => { const asked = last.get(key); return asked ? now() - asked.at : 0; },
    /** Nuxt's own purge, which it skips once `getCachedData` is the console's: a key no reader holds any longer (Nuxt's count,
     *  `_deps`) loses its read (Nuxt's entry), which holds its readers' closures, and through them the page they drew: without it a
     *  tab kept every page it ever showed. Its answer is kept, for the page seen again. */
    left(app: NuxtApp, key: string) {
      if (app._asyncData[key]?._deps) return;   // another reader holds it, or a new one already
      Reflect.deleteProperty(app._asyncData, key);   // plain objects, by key
      last.delete(key);
      acted.delete(key);
      keep(app, key, feed.acts, true);
    },
  };
}

const RULE = readRule();

let inBrowser = false;   // set while `browserReads` runs its `make`

/** What `make` starts to read is not read by the server (`server: false` of Nuxt), unless `server` says the page shown draws it (card 596, ADR 0104 D1):
 *  the word goes where the decision is taken. Only a read *begun* during this synchronous call is concerned (`make` is called in a `setup`, where they all begin);
 *  the flag is given back at the end, after a throw and when nested. */
export function browserReads<R>(make: () => R, server = false): R {
  const outer = inBrowser;
  inBrowser = !server;
  try { return make(); } finally { inBrowser = outer; }
}

/** Asks `reads` before the page that draws them is there: at the server as soon as it knows which page it draws (plugins/first.server.ts), in the browser
 *  once the reader points at a link to it, and at the latest when he goes there (plugins/ahead.client.ts). */
export function readAhead(reads: readonly ConsoleRead[]) {
  const app = useNuxtApp();
  for (const read of reads) RULE.ahead(app, read);
}

let redrawing: Promise<unknown> = Promise.resolve();   // until what the server drew on answers of a moment ago is asked again

/** The keys this render draws on an answer of a moment ago (`readRule`), for the page to read them again. */
export const readPast = () => RULE.past(useNuxtApp());

/** Reads again, once, what the server drew the page with so (`readPast`), as soon as the page is `there`. */
export function readRedrawn(keys: readonly string[], there: Promise<unknown>) {
  const app = useNuxtApp();
  redrawing = there.then(() => RULE.redrawn(app, keys));
}

/** Whether `key` was read since the tab's last act (`readRule`), which is then no reason to read it again. */
export const readFollowed = (key: string) => RULE.followed(key);
/** How old what `key` draws is (`readRule`): its poll counts from there. */
export const readAge = (key: string) => RULE.age(key);

/** `useAsyncData` under `key`, by the rules of `readRule`; in the browser, what it read is let go once no reader holds its key (`forget`).
 *  `fresh`: the reader draws only what was read for its arrival, never the key's kept answer of a page seen again, for its page fixes something on
 *  the first answer (what the Director read, ADR 0102; the tab or the version a card opens on; the page of a list the address says), which a
 *  kept answer would fix on the past, unless nothing moved since. Every reader of a key says the same (Nuxt asks the first). `polled` and `make`: usePolledRead's,
 *  which reads on, and what it makes of each answer. `after`: the read that tells its key, or whether there is something to read (whose session this is, on which deposit a
 *  card opens): the server asks once it has answered (`later`), and draws the page with both. What the server gave no answer to (`soon`) is asked once the page is there. */
export function useRead<T, D = undefined>(key: MaybeRefOrGetter<string>, fetch: () => Promise<T>, o: Omit<AsyncDataOptions<T, T, [], D>, "getCachedData" | "transform" | "pick" | "dedupe"> & { fresh?: boolean; polled?: boolean; after?: Promise<unknown>; make?: (answer: T) => T } = {}) {
  const { fresh, polled, after, make, ...given } = o;
  const app = useNuxtApp();
  const options = { ...given, ...(inBrowser ? { server: false } : {}), ...(hydrates(app) ? { lazy: true } : {}), dedupe: RULE.first(app, toValue(key)) as "cancel" | "defer", getCachedData: RULE.cached(o) as (k: string, app: NuxtApp, ctx: { cause: Cause }) => T | undefined };
  const ask = () => RULE.noted(app, toValue(key), fetch, make, () => unref(o.default?.()) as T);
  const [name, asked] = import.meta.server && after ? RULE.later(app, after, () => toValue(key), ask) : [key, ask];
  const read = useAsyncData(name, asked, options);
  options.dedupe = RULE.dedupe;   // Nuxt took the first ask's when it made the read, and reads it here for each one after: a watch, a refresh
  const page = import.meta.server ? undefined : getCurrentScope();
  if (page) {
    forget(key);
    // An act answered once its page is gone asks nothing (`await refresh()`), unless another page draws the key: Nuxt would read it for nobody, and the next page would find that answer and ask nothing, however old.
    const { refresh } = read;
    read.refresh = read.execute = (...how) => (page.active || app._asyncData[toValue(key)]?._deps ? refresh(...how) : Promise.resolve());
  }
  seen.set(read.status, () => { const kept = app.payload.data[toValue(key)]; return kept != null && read.data.value === kept && !RULE.outdated(toValue(key)); });
  return read;
}

/** The read behind each `ready`, for `readAnswered`. */
const behind = new WeakMap<Promise<unknown>, Ref<string>>();
/** Whether each read draws an answer its key has, since the tab's last act: not the last key's, which Nuxt draws until one that changes has answered. */
const seen = new WeakMap<Ref<string>, () => boolean>();

/** A reader's `ready`: its thenable, its read remembered. */
export function readReady(read: PromiseLike<unknown> & { status: Ref<string> }): Promise<undefined> {
  const ready = Promise.resolve(read.then(() => undefined));
  behind.set(ready, read.status);
  return ready;
}

/** Resolves once the read behind a `ready` (of `readReady`) has answered what it has under way: what the page draws then was read for this visit.
 *  `ready` does not say it of a page seen again: drawn on the key's kept answer, it resolves at once, and the key is read again behind it
 *  (`cached`), in a microtask queued before this one is waited for; nor of a page its server drew on answers of a moment ago (`readRedrawn`). */
export function readAnswered(ready: Promise<unknown>): Promise<void> {
  return Promise.all([ready, redrawing]).then(() => new Promise<void>((done) => {
    const status = behind.get(ready);
    if (status?.value !== "pending") return done();
    const stop = watch(status, (now) => { if (now !== "pending") { stop(); done(); } });
  }));
}

/** To await in `<script setup>`: a read the page can be shown without, but not for long (`soon`), so that a page reached from the console is drawn once, whole.
 *  `after`, what tells its key, is waited for however long it takes. A page the server drew waits for nothing more, nor one seen again for what it draws at once (`cached`). */
export function readSoon(ready: Promise<unknown>, after: Promise<unknown> = Promise.resolve()): Promise<unknown> {
  if (import.meta.server || hydrates(useNuxtApp())) return after;
  return after.then(() => (seen.get(behind.get(ready)!)?.() ? undefined : soon(readAnswered(ready), true)));
}

/** When the reader's scope ends, or its key changes, the key it held is `left`: a tick later, as Nuxt's purge, once Nuxt counted it off
 *  and a page that replaces this one took the keys they share. */
function forget(key: MaybeRefOrGetter<string>) {
  const app = useNuxtApp();
  let held = toValue(key);
  const left = (k: string) => { void nextTick(() => RULE.left(app, k)); };
  watch(() => toValue(key), (k) => { left(held); held = k; }, { flush: "sync" });
  onScopeDispose(() => left(held));
}
