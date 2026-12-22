import type { AskReply } from "~/utils/receipt";

export function useBoardAnswer(refresh: () => Promise<unknown>) {
  const api = useBoardsApi();
  const notify = useNotify();
  const { t } = useI18n();
  const acting = useAct();
  const fail = () => notify.failed(t("board.answer.refused"), acting.failure.value);
  const answer = async (card: number, reply: AskReply) => {
    let said = { told: "", why: "" };
    if (!(await acting.run(async () => { said = await api.answer(card, reply); }))) return fail();
    if (said.told === "held" || (!said.told && said.why)) notify.held(t("board.answer.notTold"), said.why);
    else notify.said(t("board.answer.sent"));
    await refresh();
  };
  const retell = async (card: number, line: number) => {
    let said = { name: "", outcome: "", why: "" };
    if (!(await acting.run(async () => { said = await api.retell(card, line); }))) return fail();
    if (said.outcome === "held") notify.held(t("board.answer.notTold"), said.why);
    else notify.said(t("board.answer.again", { name: said.name }));
    await refresh();
  };
  return { answer, retell, busy: acting.busy };
}
