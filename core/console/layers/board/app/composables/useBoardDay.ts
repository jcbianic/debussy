// The lines of one UTC day of the whole journal and what its runs called, read in the browser and followed while the day is today (card 671).
import type { JournalLine } from "~/utils/journal";
import type { DayCall } from "../utils/boardDay";

const PAGE = 500;

export function useBoardDay(day: () => string) {
  const api = useBoardsApi();
  const tongue = useTongue();
  const page = (query: Record<string, string | number>) => api.journal({ scope: "*", ...query });
  const mine = (lines: JournalLine[], of: string) => lines.filter((l) => l.at.startsWith(of));

  /** A page is the last 500 lines of what it is asked: the earlier ones are asked back to the first of the day. */
  async function whole(of: string) {
    let read = await page({ day: of });
    const lines = [...read.lines];
    while (read.lines.length === PAGE) {
      read = await page({ before: read.lines[0]!.id });
      const kept = mine(read.lines, of);
      lines.unshift(...kept);
      if (kept.length < read.lines.length) break;
    }
    return lines;
  }

  const callsOf = (of: string) => api.calls(of);

  // A big day weighs a megabyte: the browser reads it, never the page the server draws.
  const data = shallowRef<{ lines: JournalLine[]; calls: DayCall[] } | null>(null);
  const error = shallowRef<unknown>(null);
  async function refresh() {
    const of = day();
    try {
      const [lines, calls] = await Promise.all([whole(of), callsOf(of).catch((e) => {
        if (of === day()) failed.value = errorText(e, tongue.value);   // the network stands on its lines
        return [];
      })]);
      if (of === day()) { data.value = { lines, calls }; later.value = null; error.value = null; }
    } catch (e) {
      if (of === day()) error.value = e;
    }
  }
  onMounted(() => watch(day, () => { data.value = null; error.value = null; void refresh(); }, { immediate: true }));
  const newer = ref<JournalLine[]>([]);
  const later = shallowRef<DayCall[] | null>(null);   // the calls read since: a run says them once ended
  const failed = ref("");
  let unfinished = "";   // the day taken up while it was today: read once more after it ended, for its last lines
  watch(day, (of) => { newer.value = []; later.value = null; failed.value = ""; unfinished = of === journalUtcDay(Date.now()) ? of : ""; }, { flush: "sync", immediate: true });
  const lines = computed(() => data.value && (newer.value.length ? [...data.value.lines, ...newer.value] : data.value.lines));
  const calls = computed(() => later.value ?? data.value?.calls ?? []);

  async function follow() {
    if (!data.value) { if (error.value) await refresh(); return; }
    const of = day(), today = journalUtcDay(Date.now());
    if (of !== today && of !== unfinished) return;
    try {
      let after = lines.value!.reduce((max, l) => Math.max(max, l.id), 0);
      if (!after) await refresh();
      for (let more = after > 0; more;) {
        const got = await page({ after });
        if (of !== day()) return;
        const held = new Set(lines.value!.map((l) => l.id));
        const fresh = mine(got.lines, of).filter((l) => !held.has(l.id));
        if (fresh.length) newer.value = [...newer.value, ...fresh];
        more = got.more && got.lines.length > 0;
        after = got.lines.reduce((max, l) => Math.max(max, l.id), after);
      }
      const ran = await callsOf(of);
      if (of !== day()) return;
      if (JSON.stringify(ran) !== JSON.stringify(calls.value)) later.value = ran;
      failed.value = "";
      if (of !== today) unfinished = "";
    } catch (e) {
      if (of === day()) failed.value = errorText(e, tongue.value);
    }
  }
  usePolling(follow, { key: day });

  // A day without a line points to the last one that has some (the journal read without a day says it).
  const latest = ref("");
  watch(() => [day(), lines.value?.length === 0] as const, async ([of, empty]) => {
    latest.value = "";
    if (!empty) return;
    try {
      const last = (await page({})).day;
      if (of === day() && last !== of) latest.value = last;
    } catch { /* the sentence stands without its button */ }
  }, { immediate: true });

  const failure = computed(() => failed.value || (error.value ? errorText(error.value, tongue.value) : ""));
  return { lines, calls, failure, latest };
}
