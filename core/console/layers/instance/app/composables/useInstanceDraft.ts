// The instance's draft, for the header's « Publier (N) »: what waits in it and how the last publication went (read again and again: a
// read of files the gateway's mark stamps, read again when it moves as a read of the ledger is), and the one act, to ask its publication
// (the Director's alone; the `debussy start` that runs takes the ask). What the ask answers is shown at once, the next read then follows
// the engine.
import { instanceRefusal } from "../utils/instance";

export function useInstanceDraft(instance: () => string) {
  const api = useInstanceApi();
  const asyncData = useRead("instance-draft", () => api.draft());
  const { data: draft } = asyncData;
  const read = async () => { draft.value = keepSame(draft.value, await api.draft()); };
  usePolling(read, { key: "instance-draft", ms: SHELL_MS });
  usePolling(read, { key: "instance-draft", during: () => !!draft.value?.asked || draft.value?.outcome?.state === "publishing" });   // a publication under way is followed step by step

  const asking = useAct();
  const tongue = useTongue();
  const publish = () => asking.run(async () => {
    try { draft.value = await api.publishDraft(); } catch (e) {
      const refusal = instanceRefusal(e, "publish", tongue.value);
      if (!refusal) throw e;
      await refreshNuxtData(["instance-upkeep"]);   // the alert shows at once if it was missing
      throw new Error(refusal, { cause: e });
    }
  });

  // The Director has seen a publication's alert once its window was closed on it: the `at` of that outcome, kept per instance in a cookie
  // (the server draws the bar and reads it, so the pill does not flash; a host shares its cookies between ports, hence the map).
  const seen = useCookie<Record<string, string>>("debussy-draft-seen", { default: () => ({}), maxAge: 60 * 60 * 24 * 365, path: "/", sameSite: "lax" });
  const now = useNow();
  const state = computed(() => draftState(draft.value, now.value, seen.value?.[instance()] ?? ""));
  const force = computed(() => draftForce(state.value, draft.value));
  const open = useState("instance-draft-open", () => false);
  watch(open, (isOpen, wasOpen) => {
    const o = draft.value?.outcome;
    if (wasOpen && !isOpen && instance() && state.value === "published" && alerts(o)) seen.value = { ...seen.value, [instance()]: o!.at };
  });
  // The palette's act: only when a gesture waits, and it opens the window, it never publishes (a publication cannot be undone).
  const command = computed(() => (force.value === "act" ? () => { open.value = true; } : undefined));
  watch(state, (s) => { if (!s) open.value = false; });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, draft, publish, state, force, open, command, publishing: asking.busy, failure: asking.failure };
}
