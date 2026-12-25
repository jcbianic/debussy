import type { CostWindow } from "../utils/assignments";

export function useAgentCosts(id: Ref<string>, window: Ref<CostWindow>, shown: Ref<boolean>) {
  const reads = agentReads();
  const { data, error, ready } = useAgentShown(() => shown.value, () => reads.costs(id.value, window.value));
  return { data, error, ready };
}
