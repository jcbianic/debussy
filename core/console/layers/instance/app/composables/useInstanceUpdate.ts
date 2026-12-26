import { instanceRefusal } from "../utils/instance";

export function useInstanceUpdate() {
  const api = useInstanceApi();
  const { data: update, refresh } = useRead(...readOf(instanceReads(api).update()));   // nothing until it is read, null when the gateway does not say it
  usePolling(refresh, { key: "instance-update", ms: 300_000 });

  const act = useAct();
  async function checkInstanceUpdate() {
    await act.run(async () => { update.value = await api.update(true); });
  }
  const asking = useAct();
  const tongue = useTongue();
  const transition = useInstanceTransition();
  const lead = useLead();
  async function applyInstanceUpdate(version?: string) {
    return asking.run(async () => {
      const go = lead();
      try { await api.apply(version); } catch (e) {
        const refusal = instanceRefusal(e, "update", tongue.value);
        if (!refusal) throw e;
        await refreshNuxtData(["instance-upkeep"]);   // the alert shows at once if it was missing
        throw new Error(refusal, { cause: e });
      }
      transition.value = { kind: "update", phase: "asked" };
      await refreshNuxtData("instance-upkeep");
      await go("/instance");
    });
  }

  return {
    update, check: checkInstanceUpdate, checking: act.busy, failure: act.failure,
    apply: applyInstanceUpdate, applying: asking.busy, applyFailure: asking.failure,
  };
}
