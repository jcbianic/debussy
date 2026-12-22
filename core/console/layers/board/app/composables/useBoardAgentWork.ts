// read only while an agent is chosen, again when the ledger moves (/changes, ADR 0087), under one key per board and agent so that the peek and the panel share the read
import type { BoardAgentWork } from "../utils/boardTeam";

export function useBoardAgentWork(board: MaybeRefOrGetter<string>, agent: MaybeRefOrGetter<string>) {
  const api = useBoardsApi();
  let flying: { at: string; answer: Promise<BoardAgentWork> } | undefined;
  const fetch = () => {
    const [b, a] = [toValue(board), toValue(agent)];
    if (!a) return Promise.resolve(null);
    if (flying?.at !== `${b}/${a}`) {
      const answer = api.agentWork(b, a);
      const mine = { at: `${b}/${a}`, answer };
      flying = mine;
      void answer.then(() => { if (flying === mine) flying = undefined; }, () => { if (flying === mine) flying = undefined; });
    }
    return flying!.answer;
  };
  const read = usePolledRead<BoardAgentWork | null, null>(() => `board-agent-work-${toValue(board)}-${toValue(agent)}`, fetch, { during: () => !!toValue(agent), default: () => null });   // null, not read, while none is chosen
  return { work: read.data, refresh: read.refresh, ready: read.ready };
}
